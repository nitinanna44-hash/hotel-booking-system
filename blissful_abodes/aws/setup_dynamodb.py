"""Provision AWS DynamoDB tables and GSIs for Blissful Abodes.

Run once before deploying to AWS (or against DynamoDB Local):
    python aws/setup_dynamodb.py
"""

import os
import sys
import boto3
from botocore.exceptions import ClientError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import Config


def get_dynamodb_client():
    kwargs = {"region_name": Config.AWS_REGION}
    if Config.DYNAMODB_ENDPOINT_URL:
        kwargs["endpoint_url"] = Config.DYNAMODB_ENDPOINT_URL
    return boto3.client("dynamodb", **kwargs)


TABLE_DEFINITIONS = [
    {
        "TableName": Config.USERS_TABLE,
        "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
        "AttributeDefinitions": [
            {"AttributeName": "user_id", "AttributeType": "S"},
            {"AttributeName": "email", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "EmailIndex",
                "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        "BillingMode": "PAY_PER_REQUEST",
    },
    {
        "TableName": Config.ROOMS_TABLE,
        "KeySchema": [{"AttributeName": "room_id", "KeyType": "HASH"}],
        "AttributeDefinitions": [
            {"AttributeName": "room_id", "AttributeType": "S"},
            {"AttributeName": "category", "AttributeType": "S"},
            {"AttributeName": "price_per_night", "AttributeType": "N"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "CategoryPriceIndex",
                "KeySchema": [
                    {"AttributeName": "category", "KeyType": "HASH"},
                    {"AttributeName": "price_per_night", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        "BillingMode": "PAY_PER_REQUEST",
    },
    {
        "TableName": Config.BOOKINGS_TABLE,
        "KeySchema": [{"AttributeName": "booking_id", "KeyType": "HASH"}],
        "AttributeDefinitions": [
            {"AttributeName": "booking_id", "AttributeType": "S"},
            {"AttributeName": "user_id", "AttributeType": "S"},
            {"AttributeName": "room_id", "AttributeType": "S"},
            {"AttributeName": "check_in", "AttributeType": "S"},
            {"AttributeName": "created_at", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "UserBookingsIndex",
                "KeySchema": [
                    {"AttributeName": "user_id", "KeyType": "HASH"},
                    {"AttributeName": "created_at", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "RoomBookingsIndex",
                "KeySchema": [
                    {"AttributeName": "room_id", "KeyType": "HASH"},
                    {"AttributeName": "check_in", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
        ],
        "BillingMode": "PAY_PER_REQUEST",
    },
    {
        "TableName": Config.STAFF_TABLE,
        "KeySchema": [{"AttributeName": "staff_id", "KeyType": "HASH"}],
        "AttributeDefinitions": [
            {"AttributeName": "staff_id", "AttributeType": "S"},
            {"AttributeName": "department", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "DepartmentIndex",
                "KeySchema": [
                    {"AttributeName": "department", "KeyType": "HASH"},
                    {"AttributeName": "staff_id", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        "BillingMode": "PAY_PER_REQUEST",
    },
    {
        "TableName": Config.NOTIFICATIONS_TABLE,
        "KeySchema": [
            {"AttributeName": "recipient_scope", "KeyType": "HASH"},
            {"AttributeName": "notification_id", "KeyType": "RANGE"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "recipient_scope", "AttributeType": "S"},
            {"AttributeName": "notification_id", "AttributeType": "S"},
        ],
        "BillingMode": "PAY_PER_REQUEST",
    },
    {
        "TableName": Config.CONTENT_TABLE,
        "KeySchema": [{"AttributeName": "content_key", "KeyType": "HASH"}],
        "AttributeDefinitions": [{"AttributeName": "content_key", "AttributeType": "S"}],
        "BillingMode": "PAY_PER_REQUEST",
    },
]


def ensure_tables():
    client = get_dynamodb_client()
    existing = set(client.list_tables().get("TableNames", []))
    for spec in TABLE_DEFINITIONS:
        name = spec["TableName"]
        if name in existing:
            print(f"[SKIP] Table '{name}' already exists.")
            continue
        try:
            client.create_table(**spec)
            print(f"[CREATE] Provisioning table '{name}'...")
            waiter = client.get_waiter("table_exists")
            waiter.wait(TableName=name)
            print(f"[READY] Table '{name}' is ACTIVE.")
        except ClientError as exc:
            print(f"[ERROR] Failed to create '{name}': {exc}")
            raise


if __name__ == "__main__":
    ensure_tables()
