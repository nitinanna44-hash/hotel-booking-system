"""Public storefront routes: homepage, rooms catalog, room details, availability API, about, contact."""

from __future__ import annotations

from datetime import date, timedelta
import math
from flask import Blueprint, flash, jsonify, render_template, request

from config import Config
from routes import calculate_booking_totals, parse_stay_dates
from services.dynamodb_service import db_service
from services.sns_service import sns_service

rooms_bp = Blueprint("rooms", __name__)


@rooms_bp.route("/")
def index():
    all_rooms = db_service.list_rooms()
    homepage_content = db_service.get_content("homepage") or {}
    categories_doc = db_service.get_content("categories") or {}
    categories_meta = categories_doc.get("items", [])

    # Pick signature showcase rooms across elite categories
    featured_ids = ["BA-701", "BA-501", "BA-401", "BA-301", "BA-601", "BA-201"]
    rooms_by_id = {r["room_id"]: r for r in all_rooms}
    featured_rooms = [rooms_by_id[rid] for rid in featured_ids if rid in rooms_by_id]
    if len(featured_rooms) < 6:
        featured_rooms = all_rooms[:6]

    default_check_in = (date.today() + timedelta(days=2)).isoformat()
    default_check_out = (date.today() + timedelta(days=5)).isoformat()

    return render_template(
        "index.html",
        featured_rooms=featured_rooms,
        categories_meta=categories_meta,
        total_rooms=len(all_rooms),
        homepage=homepage_content,
        default_check_in=default_check_in,
        default_check_out=default_check_out,
    )


def _filter_rooms(
    all_rooms: list[dict],
    category: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    guests: int | None = None,
    availability: str = "",
    search_query: str = "",
    check_in: str = "",
    check_out: str = "",
    sort_by: str = "room_id",
) -> tuple[list[dict], str | None]:
    """Shared filtering and sorting helper for HTML catalog and JSON /api/rooms."""
    dates_valid = False
    date_warning = None
    if check_in and check_out:
        _, _, _, err = parse_stay_dates(check_in, check_out)
        if err:
            date_warning = err
        else:
            dates_valid = True

    filtered = []
    q_lower = search_query.strip().lower()
    for room in all_rooms:
        if category and room.get("category") != category:
            continue
        price = float(room.get("price_per_night", 0))
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue
        if guests is not None and int(room.get("max_guests", 1)) < guests:
            continue
        if availability and room.get("availability_status") != availability:
            continue
        if q_lower:
            haystack = " ".join(
                [
                    room.get("room_id", ""),
                    room.get("room_name", ""),
                    room.get("category", ""),
                    room.get("wing", ""),
                    room.get("view", ""),
                    room.get("description", ""),
                    " ".join(room.get("facilities", [])),
                ]
            ).lower()
            if q_lower not in haystack:
                continue
        if dates_valid:
            is_avail, _ = db_service.is_room_available_for_dates(
                room["room_id"], check_in, check_out
            )
            if not is_avail:
                continue
        filtered.append(room)

    if sort_by == "price_asc":
        filtered.sort(key=lambda r: float(r.get("price_per_night", 0)))
    elif sort_by == "price_desc":
        filtered.sort(key=lambda r: float(r.get("price_per_night", 0)), reverse=True)
    elif sort_by == "capacity_desc":
        filtered.sort(key=lambda r: int(r.get("max_guests", 1)), reverse=True)
    else:
        filtered.sort(key=lambda r: r.get("room_id", ""))

    return filtered, date_warning


@rooms_bp.route("/rooms")
def catalog():
    all_rooms = db_service.list_rooms()

    category = (request.args.get("category") or "").strip()
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    guests = request.args.get("guests", type=int)
    availability = (request.args.get("availability") or "").strip()
    search_query = (request.args.get("q") or "").strip()
    check_in = (request.args.get("check_in") or "").strip()
    check_out = (request.args.get("check_out") or "").strip()
    sort_by = (request.args.get("sort") or "room_id").strip()
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = 12

    filtered, date_warning = _filter_rooms(
        all_rooms,
        category=category,
        min_price=min_price,
        max_price=max_price,
        guests=guests,
        availability=availability,
        search_query=search_query,
        check_in=check_in,
        check_out=check_out,
        sort_by=sort_by,
    )
    if date_warning:
        flash(date_warning, "warning")

    total_matches = len(filtered)
    total_pages = max(1, math.ceil(total_matches / per_page))
    page = min(page, total_pages)
    start = (page - 1) * per_page
    paginated_rooms = filtered[start : start + per_page]

    return render_template(
        "rooms.html",
        rooms=paginated_rooms,
        total_matches=total_matches,
        page=page,
        total_pages=total_pages,
        categories=Config.ROOM_CATEGORIES,
        filters={
            "category": category,
            "min_price": min_price if min_price is not None else "",
            "max_price": max_price if max_price is not None else "",
            "guests": guests if guests is not None else "",
            "availability": availability,
            "q": request.args.get("q", ""),
            "check_in": check_in,
            "check_out": check_out,
            "sort": sort_by,
        },
    )


@rooms_bp.route("/api/rooms")
def list_rooms_api():
    """JSON endpoint for live frontend filtering and availability counting."""
    filtered, date_warning = _filter_rooms(
        db_service.list_rooms(),
        category=(request.args.get("category") or "").strip(),
        min_price=request.args.get("min_price", type=float),
        max_price=request.args.get("max_price", type=float),
        guests=request.args.get("guests", type=int),
        availability=(request.args.get("availability") or "").strip(),
        search_query=(request.args.get("q") or "").strip(),
        check_in=(request.args.get("check_in") or "").strip(),
        check_out=(request.args.get("check_out") or "").strip(),
        sort_by=(request.args.get("sort") or "room_id").strip(),
    )
    limit = min(50, max(1, request.args.get("limit", default=20, type=int)))
    return jsonify(
        {
            "total": len(filtered),
            "warning": date_warning,
            "rooms": filtered[:limit],
        }
    )


@rooms_bp.route("/rooms/<room_id>")
def details(room_id: str):
    room = db_service.get_room_by_id(room_id)
    if not room:
        flash(f"Room '{room_id}' could not be found.", "warning")
        return render_template("404.html"), 404

    similar_rooms = [
        r
        for r in db_service.list_rooms()
        if r.get("category") == room.get("category") and r.get("room_id") != room_id
    ][:3]

    default_check_in = request.args.get("check_in") or (date.today() + timedelta(days=2)).isoformat()
    default_check_out = request.args.get("check_out") or (date.today() + timedelta(days=5)).isoformat()

    return render_template(
        "room_details.html",
        room=room,
        similar_rooms=similar_rooms,
        default_check_in=default_check_in,
        default_check_out=default_check_out,
    )


@rooms_bp.route("/api/rooms/<room_id>/availability")
def check_availability_api(room_id: str):
    room = db_service.get_room_by_id(room_id)
    if not room:
        return jsonify({"available": False, "message": "Room not found."}), 404

    check_in_str = request.args.get("check_in", "")
    check_out_str = request.args.get("check_out", "")
    guests = request.args.get("guests", default=1, type=int)
    promo_code = request.args.get("promo_code", "")

    _, _, nights, date_err = parse_stay_dates(check_in_str, check_out_str)
    if date_err:
        return jsonify({"available": False, "message": date_err}), 400

    max_guests = int(room.get("max_guests", 1))
    if guests < 1 or guests > max_guests:
        return jsonify(
            {
                "available": False,
                "message": f"This suite accommodates up to {max_guests} guests.",
            }
        ), 400

    is_avail, msg = db_service.is_room_available_for_dates(
        room_id, check_in_str, check_out_str
    )
    pricing = calculate_booking_totals(
        room["price_per_night"], nights, promo_code=promo_code, category=room["category"]
    )
    return jsonify(
        {
            "available": is_avail,
            "message": msg,
            "pricing": pricing,
            "currency": Config.CURRENCY_SYMBOL,
        }
    )


@rooms_bp.route("/about")
def about():
    homepage = db_service.get_content("homepage") or {}
    total_rooms = len(db_service.list_rooms())
    return render_template("about.html", homepage=homepage, total_rooms=total_rooms)


@rooms_bp.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        subject = (request.form.get("subject") or "Concierge Inquiry").strip()
        message = (request.form.get("message") or "").strip()

        if len(name) < 2 or "@" not in email or len(message) < 10:
            flash("Please provide your name, a valid email, and a detailed message.", "danger")
            return render_template("contact.html")

        sns_service.send_admin_alert(
            f"Guest Contact Inquiry: {subject}",
            f"From: {name} <{email}>\n\n{message}",
            {"sender_email": email},
        )
        flash(
            "Thank you for contacting Blissful Abodes Concierge. Our team will respond shortly.",
            "success",
        )
        return render_template("contact.html", submitted=True)

    return render_template("contact.html")
