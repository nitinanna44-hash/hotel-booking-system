"""Shared route helpers, RBAC decorators, and server-side pricing calculations."""

from __future__ import annotations

from datetime import date
from functools import wraps
from typing import Any

from flask import flash, redirect, session, url_for

from config import Config
from services.dynamodb_service import db_service


def get_current_user() -> dict[str, Any] | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db_service.get_user_by_id(user_id)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user or not user.get("is_active", True):
            session.clear()
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if not user or not user.get("is_active", True):
                session.clear()
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login"))
            if user.get("role") not in allowed_roles:
                flash("You do not have permission to access that dashboard.", "danger")
                return redirect(url_for("rooms.index"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def calculate_booking_totals(
    price_per_night: float, nights: int, promo_code: str = "", category: str = ""
) -> dict[str, float]:
    """Compute authoritative server-side pricing breakdown for a reservation."""
    nights = max(1, int(nights))
    nightly = float(price_per_night)
    room_subtotal = round(nightly * nights, 2)

    discount_amount = 0.0
    code = (promo_code or "").strip().upper()
    if code == "BLISS15" and nights >= 3:
        discount_amount = round(room_subtotal * 0.15, 2)
    elif code == "VIP10":
        discount_amount = round(room_subtotal * 0.10, 2)

    discounted_subtotal = max(0.0, room_subtotal - discount_amount)
    taxes = round(discounted_subtotal * Config.TAX_RATE, 2)
    service_charge = round(discounted_subtotal * Config.SERVICE_CHARGE_RATE, 2)
    resort_fee = round(Config.RESORT_FEE_PER_NIGHT * nights, 2)
    total_amount = round(discounted_subtotal + taxes + service_charge + resort_fee, 2)

    return {
        "price_per_night": nightly,
        "nights": nights,
        "room_subtotal": room_subtotal,
        "discount_amount": discount_amount,
        "taxes": taxes,
        "service_charge": service_charge,
        "resort_fee": resort_fee,
        "total_amount": total_amount,
    }


def parse_stay_dates(check_in_str: str, check_out_str: str) -> tuple[date | None, date | None, int, str | None]:
    """Validate ISO dates for check-in/check-out and return (check_in, check_out, nights, error)."""
    try:
        check_in = date.fromisoformat((check_in_str or "").strip())
        check_out = date.fromisoformat((check_out_str or "").strip())
    except ValueError:
        return None, None, 0, "Please provide valid check-in and check-out dates."

    if check_in < date.today():
        return None, None, 0, "Check-in date cannot be in the past."
    if check_out <= check_in:
        return None, None, 0, "Check-out date must be at least one night after check-in."

    nights = (check_out - check_in).days
    if nights > 60:
        return None, None, 0, "Online reservations are limited to 60 nights. Contact concierge for extended stays."
    return check_in, check_out, nights, None
