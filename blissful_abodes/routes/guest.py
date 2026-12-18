"""Guest dashboard routes: reservation history, profile management, and notifications."""

from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from routes import get_current_user, login_required
from services.dynamodb_service import db_service

guest_bp = Blueprint("guest", __name__, url_prefix="/guest")


@guest_bp.route("/dashboard")
@login_required
def dashboard():
    user = get_current_user()
    bookings = db_service.list_bookings_by_user(user["user_id"])
    today_iso = date.today().isoformat()

    upcoming = []
    previous = []
    total_spent = 0.0

    for booking in bookings:
        status = booking.get("status", "Confirmed")
        if status in {"Confirmed", "Checked-In"}:
            total_spent += float(booking.get("total_amount", 0))
            if booking.get("check_out", "") >= today_iso or status == "Checked-In":
                upcoming.append(booking)
            else:
                previous.append(booking)
        else:
            if status == "Checked-Out":
                total_spent += float(booking.get("total_amount", 0))
            previous.append(booking)

    notifications = db_service.list_notifications(f"GUEST#{user['user_id']}")[:8]

    return render_template(
        "guest_dashboard.html",
        user=user,
        all_bookings=bookings,
        upcoming_bookings=upcoming,
        previous_bookings=previous,
        total_bookings=len(bookings),
        total_spent=round(total_spent, 2),
        notifications=notifications,
    )


@guest_bp.route("/profile", methods=["POST"])
@login_required
def update_profile():
    user = get_current_user()
    full_name = (request.form.get("full_name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    address = (request.form.get("address") or "").strip()
    new_password = request.form.get("new_password") or ""

    if len(full_name) < 2:
        flash("Full name must be at least 2 characters.", "danger")
        return redirect(url_for("guest.dashboard"))

    updates = {
        "full_name": full_name,
        "phone": phone,
        "address": address,
    }
    if new_password:
        if len(new_password) < 8:
            flash("New password must be at least 8 characters.", "danger")
            return redirect(url_for("guest.dashboard"))
        updates["password_hash"] = generate_password_hash(new_password)

    db_service.update_user(user["user_id"], updates)
    session["user_name"] = full_name
    flash("Your personal profile has been updated.", "success")
    return redirect(url_for("guest.dashboard"))
