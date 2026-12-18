"""Reservation workflow routes: booking creation, confirmation, receipt, PDF download, cancellation."""

from __future__ import annotations

from datetime import date, timedelta
from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from routes import calculate_booking_totals, get_current_user, login_required, parse_stay_dates
from services.dynamodb_service import db_service
from services.receipt_service import generate_booking_receipt_pdf
from services.sns_service import sns_service

bookings_bp = Blueprint("bookings", __name__)


def _can_access_booking(booking: dict, user: dict) -> bool:
    if user.get("role") in {"Staff", "Administrator"}:
        return True
    return booking.get("user_id") == user.get("user_id")


@bookings_bp.route("/book/<room_id>", methods=["GET", "POST"])
@login_required
def create_booking(room_id: str):
    room = db_service.get_room_by_id(room_id)
    if not room:
        flash("The selected room was not found.", "warning")
        return redirect(url_for("rooms.catalog"))

    user = get_current_user()
    default_in = request.values.get("check_in") or (date.today() + timedelta(days=2)).isoformat()
    default_out = request.values.get("check_out") or (date.today() + timedelta(days=5)).isoformat()
    default_guests = request.values.get("guests", default=1, type=int)

    if request.method == "POST":
        check_in_str = (request.form.get("check_in") or "").strip()
        check_out_str = (request.form.get("check_out") or "").strip()
        guests = request.form.get("guests", default=1, type=int)
        guest_name = (request.form.get("guest_name") or user["full_name"]).strip()
        guest_email = (request.form.get("guest_email") or user["email"]).strip().lower()
        guest_phone = (request.form.get("guest_phone") or user.get("phone", "")).strip()
        special_requests = (request.form.get("special_requests") or "").strip()
        promo_code = (request.form.get("promo_code") or "").strip()
        payment_method = (request.form.get("payment_method") or "Credit Card").strip()
        card_last4 = (request.form.get("card_number") or "4242").replace(" ", "")[-4:] or "4242"

        _, _, nights, date_err = parse_stay_dates(check_in_str, check_out_str)
        if date_err:
            flash(date_err, "danger")
            return render_template(
                "booking.html",
                room=room,
                user=user,
                check_in=check_in_str,
                check_out=check_out_str,
                guests=guests,
            )

        max_guests = int(room.get("max_guests", 1))
        if guests < 1 or guests > max_guests:
            flash(f"Guest count must be between 1 and {max_guests} for this room.", "danger")
            return render_template(
                "booking.html",
                room=room,
                user=user,
                check_in=check_in_str,
                check_out=check_out_str,
                guests=guests,
            )

        # Real-time server-side overlap & status validation
        available, avail_msg = db_service.is_room_available_for_dates(
            room_id, check_in_str, check_out_str
        )
        if not available:
            flash(avail_msg, "danger")
            return render_template(
                "booking.html",
                room=room,
                user=user,
                check_in=check_in_str,
                check_out=check_out_str,
                guests=guests,
            )

        pricing = calculate_booking_totals(
            room["price_per_night"], nights, promo_code=promo_code, category=room["category"]
        )

        booking = db_service.create_booking(
            {
                "user_id": user["user_id"],
                "guest_name": guest_name,
                "guest_email": guest_email,
                "guest_phone": guest_phone,
                "room_id": room["room_id"],
                "room_name": room["room_name"],
                "room_category": room["category"],
                "check_in": check_in_str,
                "check_out": check_out_str,
                "nights": pricing["nights"],
                "guests": guests,
                "price_per_night": pricing["price_per_night"],
                "room_subtotal": pricing["room_subtotal"],
                "discount_amount": pricing["discount_amount"],
                "taxes": pricing["taxes"],
                "service_charge": pricing["service_charge"],
                "resort_fee": pricing["resort_fee"],
                "total_amount": pricing["total_amount"],
                "promo_code": promo_code.upper() if pricing["discount_amount"] > 0 else "",
                "payment_method": f"{payment_method} •••• {card_last4}",
                "payment_status": "Paid",
                "status": "Confirmed",
                "special_requests": special_requests,
            }
        )

        # If check-in is today, mark room as Reserved/Occupied appropriately
        if check_in_str == date.today().isoformat():
            db_service.update_room(room_id, {"availability_status": "Occupied"})

        # Trigger AWS SNS Guest Confirmation & Staff Alert
        sns_service.send_booking_confirmation(booking, user)
        sns_service.notify_staff_new_reservation(booking)

        flash(f"Reservation {booking['booking_id']} confirmed!", "success")
        return redirect(url_for("bookings.confirmation", booking_id=booking["booking_id"]))

    _, _, initial_nights, err = parse_stay_dates(default_in, default_out)
    if err:
        initial_nights = 3
    initial_pricing = calculate_booking_totals(room["price_per_night"], initial_nights)

    return render_template(
        "booking.html",
        room=room,
        user=user,
        check_in=default_in,
        check_out=default_out,
        guests=min(max(1, default_guests), int(room.get("max_guests", 1))),
        pricing=initial_pricing,
    )


@bookings_bp.route("/booking/confirmation/<booking_id>")
@login_required
def confirmation(booking_id: str):
    booking = db_service.get_booking_by_id(booking_id)
    user = get_current_user()
    if not booking or not _can_access_booking(booking, user):
        flash("Reservation not found or access denied.", "danger")
        return redirect(url_for("guest.dashboard"))

    room = db_service.get_room_by_id(booking["room_id"])
    return render_template("confirmation.html", booking=booking, room=room)


@bookings_bp.route("/booking/receipt/<booking_id>")
@login_required
def receipt(booking_id: str):
    booking = db_service.get_booking_by_id(booking_id)
    user = get_current_user()
    if not booking or not _can_access_booking(booking, user):
        flash("Receipt not found or access denied.", "danger")
        return redirect(url_for("guest.dashboard"))

    room = db_service.get_room_by_id(booking["room_id"])
    return render_template("receipt.html", booking=booking, room=room)


@bookings_bp.route("/booking/receipt/<booking_id>/pdf")
@login_required
def receipt_pdf(booking_id: str):
    booking = db_service.get_booking_by_id(booking_id)
    user = get_current_user()
    if not booking or not _can_access_booking(booking, user):
        flash("Receipt not found or access denied.", "danger")
        return redirect(url_for("guest.dashboard"))

    room = db_service.get_room_by_id(booking["room_id"])
    pdf_bytes = generate_booking_receipt_pdf(booking, room)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="BlissfulAbodes_Receipt_{booking_id}.pdf"'
        },
    )


@bookings_bp.route("/booking/cancel/<booking_id>", methods=["POST"])
@login_required
def cancel_booking(booking_id: str):
    booking = db_service.get_booking_by_id(booking_id)
    user = get_current_user()
    if not booking or not _can_access_booking(booking, user):
        flash("Booking not found or unauthorized action.", "danger")
        return redirect(url_for("guest.dashboard"))

    if booking.get("status") != "Confirmed":
        flash(
            f"Only 'Confirmed' bookings can be cancelled (current status: {booking.get('status')}).",
            "warning",
        )
        return redirect(request.referrer or url_for("guest.dashboard"))

    db_service.update_booking(
        booking_id, {"status": "Cancelled", "payment_status": "Refund Initiated"}
    )
    if booking.get("check_in") == date.today().isoformat():
        db_service.update_room(booking["room_id"], {"availability_status": "Available"})

    sns_service.send_booking_cancellation(booking, cancelled_by=user.get("role", "Guest"))
    flash(f"Reservation {booking_id} has been cancelled and refund initiated.", "info")

    if session.get("role") == "Staff":
        return redirect(url_for("staff.dashboard"))
    if session.get("role") == "Administrator":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("guest.dashboard"))
