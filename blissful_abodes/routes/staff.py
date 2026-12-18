"""Staff dashboard routes: reservations, check-in/out, room status, and occupancy."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from routes import get_current_user, roles_required
from services.dynamodb_service import db_service
from services.sns_service import sns_service

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


@staff_bp.route("/dashboard")
@roles_required("Staff", "Administrator")
def dashboard():
    user = get_current_user()
    search_id = (request.args.get("booking_id") or "").strip().upper()
    status_filter = (request.args.get("status") or "").strip()
    room_filter = (request.args.get("room_status") or "").strip()
    room_search = (request.args.get("room_q") or "").strip().lower()

    all_bookings = db_service.list_bookings()
    filtered_bookings = []
    for booking in all_bookings:
        if search_id and search_id not in booking.get("booking_id", "").upper() and search_id not in booking.get("guest_name", "").upper():
            continue
        if status_filter and booking.get("status") != status_filter:
            continue
        filtered_bookings.append(booking)

    all_rooms = db_service.list_rooms()
    total_rooms = len(all_rooms)
    available_count = sum(1 for r in all_rooms if r.get("availability_status") == "Available")
    occupied_count = sum(1 for r in all_rooms if r.get("availability_status") == "Occupied")
    maintenance_count = sum(1 for r in all_rooms if r.get("availability_status") == "Maintenance")
    occupancy_rate = round((occupied_count / total_rooms * 100), 1) if total_rooms else 0.0

    filtered_rooms = []
    for room in all_rooms:
        if room_filter and room.get("availability_status") != room_filter:
            continue
        if room_search:
            text = f"{room.get('room_id', '')} {room.get('room_name', '')} {room.get('category', '')}".lower()
            if room_search not in text:
                continue
        filtered_rooms.append(room)

    staff_notifications = db_service.list_notifications("STAFF")[:10]

    return render_template(
        "staff_dashboard.html",
        user=user,
        bookings=filtered_bookings,
        rooms=filtered_rooms[:40],
        total_rooms=total_rooms,
        available_count=available_count,
        occupied_count=occupied_count,
        maintenance_count=maintenance_count,
        occupancy_rate=occupancy_rate,
        search_id=request.args.get("booking_id", ""),
        status_filter=status_filter,
        room_filter=room_filter,
        room_search=request.args.get("room_q", ""),
        notifications=staff_notifications,
    )


@staff_bp.route("/bookings/<booking_id>/action", methods=["POST"])
@roles_required("Staff", "Administrator")
def update_booking_status(booking_id: str):
    booking = db_service.get_booking_by_id(booking_id)
    if not booking:
        flash("Booking ID not found.", "danger")
        return redirect(url_for("staff.dashboard"))

    action = (request.form.get("action") or "").strip()
    if action == "checkin" and booking.get("status") == "Confirmed":
        db_service.update_booking(booking_id, {"status": "Checked-In"})
        db_service.update_room(booking["room_id"], {"availability_status": "Occupied"})
        flash(f"Guest checked in for {booking_id}. Room {booking['room_id']} marked Occupied.", "success")
    elif action == "checkout" and booking.get("status") == "Checked-In":
        db_service.update_booking(booking_id, {"status": "Checked-Out"})
        db_service.update_room(booking["room_id"], {"availability_status": "Available"})
        flash(f"Guest checked out for {booking_id}. Room {booking['room_id']} marked Available.", "success")
    elif action == "cancel" and booking.get("status") == "Confirmed":
        db_service.update_booking(booking_id, {"status": "Cancelled", "payment_status": "Refund Initiated"})
        sns_service.send_booking_cancellation(booking, cancelled_by="Staff")
        flash(f"Booking {booking_id} cancelled and notifications dispatched.", "info")
    else:
        flash("Invalid status transition for this booking.", "warning")

    return redirect(url_for("staff.dashboard"))


@staff_bp.route("/rooms/<room_id>/status", methods=["POST"])
@roles_required("Staff", "Administrator")
def update_room_status(room_id: str):
    new_status = (request.form.get("availability_status") or "").strip()
    if new_status not in {"Available", "Occupied", "Maintenance"}:
        flash("Invalid room status value.", "danger")
        return redirect(url_for("staff.dashboard"))

    room = db_service.update_room(room_id, {"availability_status": new_status})
    if not room:
        flash("Room not found.", "danger")
    else:
        flash(f"Room {room_id} status updated to {new_status}.", "success")
    return redirect(url_for("staff.dashboard"))


@staff_bp.route("/api/rooms/<room_id>/status", methods=["POST"])
@roles_required("Staff", "Administrator")
def update_room_status_api(room_id: str):
    """AJAX endpoint for instant room status updates from Staff Dashboard."""
    payload = request.get_json(silent=True) or {}
    new_status = (payload.get("availability_status") or "").strip()
    if new_status not in {"Available", "Occupied", "Maintenance"}:
        return jsonify({"ok": False, "message": "Invalid room status value."}), 400

    room = db_service.update_room(room_id, {"availability_status": new_status})
    if not room:
        return jsonify({"ok": False, "message": "Room not found."}), 404

    all_rooms = db_service.list_rooms()
    total_rooms = len(all_rooms)
    available_count = sum(1 for r in all_rooms if r.get("availability_status") == "Available")
    occupied_count = sum(1 for r in all_rooms if r.get("availability_status") == "Occupied")
    maintenance_count = sum(1 for r in all_rooms if r.get("availability_status") == "Maintenance")
    occupancy_rate = round((occupied_count / total_rooms * 100), 1) if total_rooms else 0.0

    return jsonify(
        {
            "ok": True,
            "room_id": room_id,
            "availability_status": new_status,
            "counts": {
                "total_rooms": total_rooms,
                "available_count": available_count,
                "occupied_count": occupied_count,
                "maintenance_count": maintenance_count,
                "occupancy_rate": occupancy_rate,
            },
        }
    )
