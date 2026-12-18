"""Administrator dashboard routes: analytics, room/user/staff/category/content CRUD."""

from __future__ import annotations

from collections import defaultdict
import os
import uuid
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from routes import get_current_user, roles_required
from services.dynamodb_service import db_service
from services.sns_service import sns_service

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _allowed_image(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def _save_uploaded_image(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    if not _allowed_image(file_storage.filename):
        return None
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    clean_name = secure_filename(file_storage.filename)
    unique_name = f"{uuid.uuid4().hex[:8]}_{clean_name}"
    target_path = os.path.join(Config.UPLOAD_FOLDER, unique_name)
    file_storage.save(target_path)
    return f"/static/images/uploads/{unique_name}"


def _compute_admin_telemetry():
    """Aggregate KPIs and Chart.js series from DynamoDB tables."""
    users = db_service.list_users()
    rooms = db_service.list_rooms()
    bookings = db_service.list_bookings()
    staff_members = db_service.list_staff()

    total_users = len(users)
    total_rooms = len(rooms)
    available_rooms = sum(1 for r in rooms if r.get("availability_status") == "Available")
    occupied_rooms = sum(1 for r in rooms if r.get("availability_status") == "Occupied")
    maintenance_rooms = sum(1 for r in rooms if r.get("availability_status") == "Maintenance")
    total_bookings = len(bookings)

    active_bookings = [b for b in bookings if b.get("status") != "Cancelled"]
    total_revenue = round(sum(float(b.get("total_amount", 0)) for b in active_bookings), 2)

    cat_revenue: dict[str, float] = defaultdict(float)
    cat_counts: dict[str, int] = defaultdict(int)
    for b in active_bookings:
        cat = b.get("room_category", "Other")
        cat_revenue[cat] += float(b.get("total_amount", 0))
        cat_counts[cat] += 1

    monthly_rev: dict[str, float] = defaultdict(float)
    monthly_count: dict[str, int] = defaultdict(int)
    for b in active_bookings:
        month_key = (b.get("check_in") or b.get("created_at") or "")[:7]
        if month_key:
            monthly_rev[month_key] += float(b.get("total_amount", 0))
            monthly_count[month_key] += 1
    sorted_months = sorted(monthly_rev.keys())

    stats = {
        "total_users": total_users,
        "total_rooms": total_rooms,
        "available_rooms": available_rooms,
        "occupied_rooms": occupied_rooms,
        "maintenance_rooms": maintenance_rooms,
        "total_bookings": total_bookings,
        "total_revenue": total_revenue,
        "staff_count": len(staff_members),
    }
    analytics = {
        "month_labels": sorted_months,
        "month_revenue": [round(monthly_rev[m], 2) for m in sorted_months],
        "month_bookings": [monthly_count[m] for m in sorted_months],
        "category_labels": list(cat_revenue.keys()),
        "category_revenue": [round(cat_revenue[c], 2) for c in cat_revenue],
        "category_bookings": [cat_counts[c] for c in cat_revenue],
        "occupancy_breakdown": [available_rooms, occupied_rooms, maintenance_rooms],
    }
    return users, rooms, bookings, staff_members, stats, analytics


@admin_bp.route("/dashboard")
@roles_required("Administrator")
def dashboard():
    user = get_current_user()
    users, rooms, bookings, staff_members, stats, analytics = _compute_admin_telemetry()
    notifications = db_service.list_notifications()[:20]
    homepage = db_service.get_content("homepage") or {}
    categories_doc = db_service.get_content("categories") or {}
    categories_meta = categories_doc.get("items", [])

    return render_template(
        "admin_dashboard.html",
        user=user,
        users=users,
        rooms=rooms,
        bookings=bookings,
        staff_members=staff_members,
        notifications=notifications,
        homepage=homepage,
        categories_meta=categories_meta,
        room_categories=Config.ROOM_CATEGORIES,
        stats=stats,
        analytics=analytics,
    )


@admin_bp.route("/api/analytics")
@roles_required("Administrator")
def analytics_api():
    """JSON endpoint for live admin KPI & chart refresh."""
    _, _, _, _, stats, analytics = _compute_admin_telemetry()
    return jsonify({"stats": stats, "analytics": analytics})


@admin_bp.route("/rooms/save", methods=["POST"])
@roles_required("Administrator")
def save_room():
    room_id = (request.form.get("room_id") or "").strip().upper()
    room_name = (request.form.get("room_name") or "").strip()
    category = (request.form.get("category") or "Standard Room").strip()
    price_per_night = request.form.get("price_per_night", type=float)
    max_guests = request.form.get("max_guests", default=2, type=int)
    bed_type = (request.form.get("bed_type") or "King Bed").strip()
    wing = (request.form.get("wing") or "Marina Wing").strip()
    view = (request.form.get("view") or "Ocean & Bay Panorama").strip()
    size_sqft = request.form.get("size_sqft", default=420, type=int)
    availability_status = (request.form.get("availability_status") or "Available").strip()
    description = (request.form.get("description") or "").strip()
    facilities_raw = (request.form.get("facilities") or "").strip()
    facilities = [f.strip() for f in facilities_raw.split(",") if f.strip()] or ["High-Speed Wi-Fi", "Smart TV"]

    if not room_name or price_per_night is None or price_per_night <= 0:
        flash("Please provide a valid room name and positive nightly rate.", "danger")
        return redirect(url_for("admin.dashboard") + "#rooms-panel")

    uploaded_path = _save_uploaded_image(request.files.get("room_image"))
    if request.files.get("room_image") and request.files["room_image"].filename and not uploaded_path:
        flash("Invalid image format. Allowed formats: PNG, JPG, JPEG, WEBP.", "danger")
        return redirect(url_for("admin.dashboard") + "#rooms-panel")

    existing = db_service.get_room_by_id(room_id) if room_id else None
    default_img_map = {
        "Standard Room": "/static/images/rooms/standard-room.svg",
        "Deluxe Room": "/static/images/rooms/deluxe-room.svg",
        "Premium Room": "/static/images/rooms/premium-room.jpg",
        "Executive Suite": "/static/images/rooms/executive-suite.jpg",
        "Luxury Suite": "/static/images/rooms/luxury-suite.jpg",
        "Family Room": "/static/images/rooms/family-room.svg",
        "Presidential Suite": "/static/images/rooms/presidential-suite.svg",
    }

    payload = {
        "room_name": room_name,
        "category": category,
        "price_per_night": round(price_per_night, 2),
        "max_guests": max(1, max_guests),
        "bed_type": bed_type,
        "wing": wing,
        "view": view,
        "size_sqft": max(200, size_sqft),
        "availability_status": availability_status,
        "description": description or f"Curated {category} with signature Blissful Abodes hospitality.",
        "facilities": facilities,
        "image_url": uploaded_path
        or (existing.get("image_url") if existing else None)
        or default_img_map.get(category, "/static/images/rooms/premium-room.jpg"),
    }

    if existing:
        db_service.update_room(room_id, payload)
        flash(f"Room {room_id} updated successfully.", "success")
    else:
        if room_id:
            payload["room_id"] = room_id
        payload.setdefault("floor", 1)
        payload.setdefault("rating", 4.9)
        payload.setdefault("tag", "Curated Sanctuary")
        created = db_service.create_room(payload)
        sns_service.send_admin_alert(
            f"New Room Added: {created['room_id']}",
            f"Admin added {created['room_name']} ({created['category']}) at ${created['price_per_night']}/night.",
        )
        flash(f"New room {created['room_id']} created successfully.", "success")

    return redirect(url_for("admin.dashboard") + "#rooms-panel")


@admin_bp.route("/rooms/<room_id>/delete", methods=["POST"])
@roles_required("Administrator")
def delete_room(room_id: str):
    db_service.delete_room(room_id)
    sns_service.send_admin_alert("Room Removed", f"Room {room_id} was removed by administrator.")
    flash(f"Room {room_id} deleted.", "info")
    return redirect(url_for("admin.dashboard") + "#rooms-panel")


@admin_bp.route("/users/<user_id>/update", methods=["POST"])
@roles_required("Administrator")
def update_user_account(user_id: str):
    new_role = request.form.get("role")
    toggle_active = request.form.get("toggle_active")
    user = db_service.get_user_by_id(user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.dashboard") + "#users-panel")

    updates = {}
    if new_role in {"Guest", "Staff", "Administrator"}:
        updates["role"] = new_role
    if toggle_active == "1":
        updates["is_active"] = not bool(user.get("is_active", True))

    if updates:
        db_service.update_user(user_id, updates)
        flash(f"User {user['full_name']} updated.", "success")
    return redirect(url_for("admin.dashboard") + "#users-panel")


@admin_bp.route("/staff/save", methods=["POST"])
@roles_required("Administrator")
def save_staff():
    staff_id = (request.form.get("staff_id") or "").strip().upper()
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    department = (request.form.get("department") or "Front Desk").strip()
    position = (request.form.get("position") or "Concierge").strip()
    shift = (request.form.get("shift") or "Morning (07:00 - 15:00)").strip()
    status = (request.form.get("status") or "Active").strip()

    if not full_name or "@" not in email:
        flash("Valid staff name and email are required.", "danger")
        return redirect(url_for("admin.dashboard") + "#staff-panel")

    payload = {
        "full_name": full_name,
        "email": email,
        "department": department,
        "position": position,
        "shift": shift,
        "status": status,
    }
    if staff_id:
        existing = [s for s in db_service.list_staff() if s.get("staff_id") == staff_id]
        if existing:
            db_service.update_staff(staff_id, payload)
            flash(f"Staff profile {staff_id} updated.", "success")
            return redirect(url_for("admin.dashboard") + "#staff-panel")
        payload["staff_id"] = staff_id

    created = db_service.create_staff(payload)
    # Optionally provision login account if password supplied
    temp_password = request.form.get("temp_password") or ""
    if len(temp_password) >= 8 and not db_service.get_user_by_email(email):
        db_service.create_user(
            {
                "full_name": full_name,
                "email": email,
                "phone": "",
                "address": Config.HOTEL_ADDRESS,
                "role": "Staff",
                "loyalty_tier": position,
                "password_hash": generate_password_hash(temp_password),
                "is_active": True,
            }
        )
    flash(f"Staff member {created['full_name']} saved.", "success")
    return redirect(url_for("admin.dashboard") + "#staff-panel")


@admin_bp.route("/staff/<staff_id>/delete", methods=["POST"])
@roles_required("Administrator")
def delete_staff(staff_id: str):
    db_service.delete_staff(staff_id)
    flash(f"Staff record {staff_id} deleted.", "info")
    return redirect(url_for("admin.dashboard") + "#staff-panel")


@admin_bp.route("/categories/save", methods=["POST"])
@roles_required("Administrator")
def save_category():
    name = (request.form.get("category_name") or "").strip()
    starting_price = request.form.get("starting_price", type=float)
    tagline = (request.form.get("tagline") or "").strip()
    description = (request.form.get("description") or "").strip()

    categories_doc = db_service.get_content("categories") or {"items": []}
    items = categories_doc.get("items", [])
    updated = False
    for item in items:
        if item.get("name") == name:
            if starting_price:
                item["starting_price"] = round(starting_price, 2)
            if tagline:
                item["tagline"] = tagline
            if description:
                item["description"] = description
            updated = True
            break

    if not updated and name:
        items.append(
            {
                "name": name,
                "starting_price": round(starting_price or 250.0, 2),
                "max_guests": 2,
                "bed_type": "King Bed",
                "image_url": "/static/images/rooms/premium-room.jpg",
                "tagline": tagline or "Luxury Sanctuary",
                "description": description or "Newly curated room tier.",
            }
        )
    db_service.set_content("categories", {"items": items})
    flash(f"Category '{name}' updated.", "success")
    return redirect(url_for("admin.dashboard") + "#content-panel")


@admin_bp.route("/content/save", methods=["POST"])
@roles_required("Administrator")
def save_content():
    payload = {
        "hero_title": (request.form.get("hero_title") or "").strip(),
        "hero_subtitle": (request.form.get("hero_subtitle") or "").strip(),
        "hero_description": (request.form.get("hero_description") or "").strip(),
        "about_headline": (request.form.get("about_headline") or "").strip(),
        "about_text": (request.form.get("about_text") or "").strip(),
        "special_offer_banner": (request.form.get("special_offer_banner") or "").strip(),
    }
    db_service.set_content("homepage", payload)
    flash("Website content updated and published.", "success")
    return redirect(url_for("admin.dashboard") + "#content-panel")
