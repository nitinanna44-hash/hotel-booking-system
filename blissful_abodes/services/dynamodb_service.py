"""DynamoDB persistence service with EC2 IAM role support and local dev store."""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError

from config import Config


def _to_decimal(obj: Any) -> Any:
    """Recursively convert floats to Decimal for DynamoDB serialization."""
    if isinstance(obj, float):
        return Decimal(str(round(obj, 2)))
    if isinstance(obj, dict):
        return {k: _to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_decimal(v) for v in obj]
    return obj


def _from_decimal(obj: Any) -> Any:
    """Recursively convert Decimal back to int/float for Python and JSON."""
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    if isinstance(obj, dict):
        return {k: _from_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_from_decimal(v) for v in obj]
    return obj


class LocalJSONBackend:
    """Thread-safe JSON-backed repository mirroring DynamoDB table schemas."""

    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self._lock = threading.RLock()

    def _path(self, table_name: str) -> str:
        return os.path.join(self.data_dir, f"{table_name}.json")

    def _read_table(self, table_name: str) -> list[dict[str, Any]]:
        path = self._path(table_name)
        with self._lock:
            if not os.path.exists(path):
                return []
            with open(path, "r", encoding="utf-8") as handle:
                try:
                    return json.load(handle)
                except json.JSONDecodeError:
                    return []

    def _write_table(self, table_name: str, items: list[dict[str, Any]]) -> None:
        path = self._path(table_name)
        with self._lock:
            tmp_path = f"{path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as handle:
                json.dump(items, handle, indent=2, default=str)
            os.replace(tmp_path, path)

    def scan(self, table_name: str) -> list[dict[str, Any]]:
        return self._read_table(table_name)

    def get_item(self, table_name: str, key: dict[str, Any]) -> dict[str, Any] | None:
        items = self._read_table(table_name)
        for item in items:
            if all(item.get(k) == v for k, v in key.items()):
                return dict(item)
        return None

    def put_item(self, table_name: str, item: dict[str, Any], key_fields: list[str]) -> dict[str, Any]:
        with self._lock:
            items = self._read_table(table_name)
            clean = _from_decimal(dict(item))
            updated = False
            for idx, existing in enumerate(items):
                if all(existing.get(k) == clean.get(k) for k in key_fields):
                    items[idx] = clean
                    updated = True
                    break
            if not updated:
                items.append(clean)
            self._write_table(table_name, items)
            return clean

    def update_item(
        self, table_name: str, key: dict[str, Any], updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        with self._lock:
            items = self._read_table(table_name)
            for idx, existing in enumerate(items):
                if all(existing.get(k) == v for k, v in key.items()):
                    existing.update(_from_decimal(updates))
                    items[idx] = existing
                    self._write_table(table_name, items)
                    return dict(existing)
            return None

    def delete_item(self, table_name: str, key: dict[str, Any]) -> bool:
        with self._lock:
            items = self._read_table(table_name)
            new_items = [
                item
                for item in items
                if not all(item.get(k) == v for k, v in key.items())
            ]
            if len(new_items) == len(items):
                return False
            self._write_table(table_name, new_items)
            return True

    def query_field(self, table_name: str, field: str, value: Any) -> list[dict[str, Any]]:
        return [
            dict(item)
            for item in self._read_table(table_name)
            if item.get(field) == value
        ]


class DynamoDBService:
    """Unified data access layer for Users, Rooms, Bookings, Staff, Notifications, and Content."""

    def __init__(self):
        self.use_local = Config.USE_LOCAL_DB
        self._local = LocalJSONBackend(Config.LOCAL_DATA_DIR) if self.use_local else None
        self._resource = None

    @property
    def resource(self):
        if self._resource is None:
            kwargs: dict[str, Any] = {"region_name": Config.AWS_REGION}
            if Config.DYNAMODB_ENDPOINT_URL:
                kwargs["endpoint_url"] = Config.DYNAMODB_ENDPOINT_URL
            # Uses IAM instance profile / environment / shared credentials automatically
            self._resource = boto3.resource("dynamodb", **kwargs)
        return self._resource

    def _table(self, name: str):
        return self.resource.Table(name)

    def _scan_all(self, table_name: str) -> list[dict[str, Any]]:
        if self.use_local:
            return self._local.scan(table_name)
        table = self._table(table_name)
        items: list[dict[str, Any]] = []
        response = table.scan()
        items.extend(response.get("Items", []))
        while "LastEvaluatedKey" in response:
            response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))
        return [_from_decimal(item) for item in items]

    def _get(self, table_name: str, key: dict[str, Any]) -> dict[str, Any] | None:
        if self.use_local:
            return self._local.get_item(table_name, key)
        resp = self._table(table_name).get_item(Key=key)
        item = resp.get("Item")
        return _from_decimal(item) if item else None

    def _put(self, table_name: str, item: dict[str, Any], key_fields: list[str]) -> dict[str, Any]:
        if self.use_local:
            return self._local.put_item(table_name, item, key_fields)
        self._table(table_name).put_item(Item=_to_decimal(item))
        return item

    def _update(
        self, table_name: str, key: dict[str, Any], updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        if self.use_local:
            return self._local.update_item(table_name, key, updates)
        if not updates:
            return self._get(table_name, key)
        expr_parts = []
        expr_names = {}
        expr_values = {}
        for idx, (field, value) in enumerate(updates.items()):
            name_token = f"#f{idx}"
            val_token = f":v{idx}"
            expr_parts.append(f"{name_token} = {val_token}")
            expr_names[name_token] = field
            expr_values[val_token] = _to_decimal(value)
        resp = self._table(table_name).update_item(
            Key=key,
            UpdateExpression="SET " + ", ".join(expr_parts),
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
            ReturnValues="ALL_NEW",
        )
        return _from_decimal(resp.get("Attributes"))

    def _delete(self, table_name: str, key: dict[str, Any]) -> bool:
        if self.use_local:
            return self._local.delete_item(table_name, key)
        self._table(table_name).delete_item(Key=key)
        return True

    def _query_gsi(
        self, table_name: str, index_name: str, key_name: str, key_value: Any
    ) -> list[dict[str, Any]]:
        if self.use_local:
            return self._local.query_field(table_name, key_name, key_value)
        resp = self._table(table_name).query(
            IndexName=index_name,
            KeyConditionExpression=Key(key_name).eq(key_value),
        )
        return [_from_decimal(item) for item in resp.get("Items", [])]

    # ------------------------------------------------------------------
    # Users CRUD
    # ------------------------------------------------------------------
    def create_user(self, user_data: dict[str, Any]) -> dict[str, Any]:
        user_data.setdefault("user_id", f"USR-{uuid.uuid4().hex[:10].upper()}")
        user_data.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        user_data.setdefault("role", "Guest")
        user_data.setdefault("is_active", True)
        return self._put(Config.USERS_TABLE, user_data, ["user_id"])

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        return self._get(Config.USERS_TABLE, {"user_id": user_id})

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        normalized = email.strip().lower()
        results = self._query_gsi(Config.USERS_TABLE, "EmailIndex", "email", normalized)
        return results[0] if results else None

    def update_user(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(Config.USERS_TABLE, {"user_id": user_id}, updates)

    def delete_user(self, user_id: str) -> bool:
        return self._delete(Config.USERS_TABLE, {"user_id": user_id})

    def list_users(self) -> list[dict[str, Any]]:
        users = self._scan_all(Config.USERS_TABLE)
        return sorted(users, key=lambda u: u.get("created_at", ""), reverse=True)

    # ------------------------------------------------------------------
    # Rooms CRUD
    # ------------------------------------------------------------------
    def create_room(self, room_data: dict[str, Any]) -> dict[str, Any]:
        room_data.setdefault("room_id", f"BA-{uuid.uuid4().hex[:6].upper()}")
        room_data.setdefault("availability_status", "Available")
        room_data.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        return self._put(Config.ROOMS_TABLE, room_data, ["room_id"])

    def get_room_by_id(self, room_id: str) -> dict[str, Any] | None:
        return self._get(Config.ROOMS_TABLE, {"room_id": room_id})

    def update_room(self, room_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(Config.ROOMS_TABLE, {"room_id": room_id}, updates)

    def delete_room(self, room_id: str) -> bool:
        return self._delete(Config.ROOMS_TABLE, {"room_id": room_id})

    def list_rooms(self) -> list[dict[str, Any]]:
        rooms = self._scan_all(Config.ROOMS_TABLE)
        return sorted(rooms, key=lambda r: r.get("room_id", ""))

    # ------------------------------------------------------------------
    # Bookings CRUD & Availability Validation
    # ------------------------------------------------------------------
    def create_booking(self, booking_data: dict[str, Any]) -> dict[str, Any]:
        booking_data.setdefault("booking_id", f"BK-{uuid.uuid4().hex[:8].upper()}")
        booking_data.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        booking_data.setdefault("status", "Confirmed")
        booking_data.setdefault("payment_status", "Paid")
        return self._put(Config.BOOKINGS_TABLE, booking_data, ["booking_id"])

    def get_booking_by_id(self, booking_id: str) -> dict[str, Any] | None:
        return self._get(Config.BOOKINGS_TABLE, {"booking_id": booking_id})

    def list_bookings(self) -> list[dict[str, Any]]:
        bookings = self._scan_all(Config.BOOKINGS_TABLE)
        return sorted(bookings, key=lambda b: b.get("created_at", ""), reverse=True)

    def list_bookings_by_user(self, user_id: str) -> list[dict[str, Any]]:
        bookings = self._query_gsi(
            Config.BOOKINGS_TABLE, "UserBookingsIndex", "user_id", user_id
        )
        return sorted(bookings, key=lambda b: b.get("created_at", ""), reverse=True)

    def list_bookings_by_room(self, room_id: str) -> list[dict[str, Any]]:
        return self._query_gsi(
            Config.BOOKINGS_TABLE, "RoomBookingsIndex", "room_id", room_id
        )

    def update_booking(self, booking_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(Config.BOOKINGS_TABLE, {"booking_id": booking_id}, updates)

    def is_room_available_for_dates(
        self, room_id: str, check_in: str, check_out: str, exclude_booking_id: str | None = None
    ) -> tuple[bool, str]:
        """Validate room operational status and absence of overlapping reservations."""
        room = self.get_room_by_id(room_id)
        if not room:
            return False, "Selected room does not exist."
        if room.get("availability_status") in {"Maintenance", "Unavailable"}:
            return False, f"Room {room_id} is currently under maintenance or unavailable."

        existing_bookings = self.list_bookings_by_room(room_id)
        for booking in existing_bookings:
            if exclude_booking_id and booking.get("booking_id") == exclude_booking_id:
                continue
            if booking.get("status") not in {"Confirmed", "Checked-In"}:
                continue
            b_in = booking.get("check_in", "")
            b_out = booking.get("check_out", "")
            if b_in < check_out and b_out > check_in:
                return (
                    False,
                    f"Room {room_id} is already reserved from {b_in} to {b_out}.",
                )
        return True, "Room is available for your selected dates."

    # ------------------------------------------------------------------
    # Staff CRUD
    # ------------------------------------------------------------------
    def create_staff(self, staff_data: dict[str, Any]) -> dict[str, Any]:
        staff_data.setdefault("staff_id", f"STF-{uuid.uuid4().hex[:6].upper()}")
        staff_data.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        staff_data.setdefault("status", "Active")
        return self._put(Config.STAFF_TABLE, staff_data, ["staff_id"])

    def list_staff(self) -> list[dict[str, Any]]:
        staff = self._scan_all(Config.STAFF_TABLE)
        return sorted(staff, key=lambda s: s.get("staff_id", ""))

    def update_staff(self, staff_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        return self._update(Config.STAFF_TABLE, {"staff_id": staff_id}, updates)

    def delete_staff(self, staff_id: str) -> bool:
        return self._delete(Config.STAFF_TABLE, {"staff_id": staff_id})

    # ------------------------------------------------------------------
    # Notifications CRUD (PK: recipient_scope, SK: notification_id)
    # ------------------------------------------------------------------
    def log_notification(
        self,
        recipient_scope: str,
        subject: str,
        message: str,
        channel: str = "SNS-Email",
        status: str = "Delivered",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        record = {
            "recipient_scope": recipient_scope,
            "notification_id": f"{now}#{uuid.uuid4().hex[:8].upper()}",
            "subject": subject,
            "message": message,
            "channel": channel,
            "status": status,
            "metadata": metadata or {},
            "created_at": now,
        }
        return self._put(
            Config.NOTIFICATIONS_TABLE,
            record,
            ["recipient_scope", "notification_id"],
        )

    def list_notifications(self, recipient_scope: str | None = None) -> list[dict[str, Any]]:
        if recipient_scope:
            if self.use_local:
                items = self._local.query_field(
                    Config.NOTIFICATIONS_TABLE, "recipient_scope", recipient_scope
                )
            else:
                resp = self._table(Config.NOTIFICATIONS_TABLE).query(
                    KeyConditionExpression=Key("recipient_scope").eq(recipient_scope)
                )
                items = [_from_decimal(i) for i in resp.get("Items", [])]
        else:
            items = self._scan_all(Config.NOTIFICATIONS_TABLE)
        return sorted(items, key=lambda n: n.get("created_at", ""), reverse=True)

    # ------------------------------------------------------------------
    # Site Content & Categories CRUD
    # ------------------------------------------------------------------
    def get_content(self, content_key: str) -> dict[str, Any] | None:
        return self._get(Config.CONTENT_TABLE, {"content_key": content_key})

    def set_content(self, content_key: str, data: dict[str, Any]) -> dict[str, Any]:
        payload = {"content_key": content_key, **data, "updated_at": datetime.now(timezone.utc).isoformat()}
        return self._put(Config.CONTENT_TABLE, payload, ["content_key"])

    def list_content(self) -> list[dict[str, Any]]:
        return self._scan_all(Config.CONTENT_TABLE)

    def health_check(self) -> dict[str, Any]:
        if self.use_local:
            return {"backend": "LocalJSONStore (DynamoDB-compatible)", "healthy": True}
        try:
            self.resource.meta.client.describe_table(TableName=Config.ROOMS_TABLE)
            return {"backend": "AWS DynamoDB", "healthy": True, "region": Config.AWS_REGION}
        except (ClientError, BotoCoreError) as exc:
            return {"backend": "AWS DynamoDB", "healthy": False, "error": str(exc)}


db_service = DynamoDBService()
