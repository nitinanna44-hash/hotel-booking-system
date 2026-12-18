"""Seed service creating 105 unique rooms, demo accounts, staff, bookings, and content."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

from werkzeug.security import generate_password_hash

from config import Config
from services.dynamodb_service import db_service

CATEGORY_SPECS = [
    {
        "category": "Standard Room",
        "prefix": "1",
        "base_price": 185.0,
        "price_step": 8.0,
        "max_guests": 2,
        "bed_type": "Queen Bed",
        "size_sqft": 340,
        "image_url": "/static/images/rooms/standard-room.svg",
        "tag": "Refined Comfort",
        "short_desc": "Tailored sanctuary with crisp Egyptian cotton linens, oak millwork, and serene courtyard ambiance.",
        "facilities": [
            "High-Speed Wi-Fi",
            "55-inch 4K Smart TV",
            "Nespresso Bar",
            "Rain Shower",
            "Climate Control",
            "In-Room Safe",
        ],
        "names": [
            "Amber Courtyard",
            "Willow Alcove",
            "Saffron Classic",
            "Ivory Haven",
            "Cedar Retreat",
            "Linen Whisper",
            "Biscuit Atelier",
            "Warm Oak",
            "Sandstone Studio",
            "Dune Quarter",
            "Goldenrod Rest",
            "Champagne Study",
            "Velvet Dusk",
            "Terracotta Quiet",
            "Pearl Classic",
        ],
    },
    {
        "category": "Deluxe Room",
        "prefix": "2",
        "base_price": 265.0,
        "price_step": 10.0,
        "max_guests": 2,
        "bed_type": "King Bed",
        "size_sqft": 440,
        "image_url": "/static/images/rooms/deluxe-room.svg",
        "tag": "Private Balcony",
        "short_desc": "Elevated comfort featuring a private Juliette balcony, Italian marble vanity, and skyline vistas.",
        "facilities": [
            "Private Balcony",
            "High-Speed Wi-Fi",
            "55-inch 4K Smart TV",
            "Marble Bathroom",
            "Nespresso Bar",
            "24/7 Room Service",
            "Minibar",
        ],
        "names": [
            "Skyline Veranda",
            "Sapphire Vista",
            "Marina Breeze",
            "Gilded Horizon",
            "Solstice Corner",
            "Bayside Terrace",
            "Topaz Balcony",
            "Aurora Overlook",
            "Meridian Deluxe",
            "Aurelia Promenade",
            "Harbor Glow",
            "Crescent Loft",
            "Cobalt View",
            "Sunlit Promenade",
            "Veridian Crest",
        ],
    },
    {
        "category": "Premium Room",
        "prefix": "3",
        "base_price": 360.0,
        "price_step": 12.0,
        "max_guests": 3,
        "bed_type": "King Bed + Lounge Chaise",
        "size_sqft": 530,
        "image_url": "/static/images/rooms/premium-room.jpg",
        "tag": "Floor-to-Ceiling Glass",
        "short_desc": "Expansive corner-lit residence with panoramic glazing, fluted walnut paneling, and bespoke chaise lounge.",
        "facilities": [
            "Panoramic Windows",
            "Evening Turndown",
            "Deep Soaking Tub",
            "High-Speed Wi-Fi",
            "65-inch OLED TV",
            "Artisanal Minibar",
            "Priority Spa Access",
        ],
        "names": [
            "Walnut Panorama",
            "Belvedere Glass",
            "Imperial Horizon",
            "Obsidian Silk",
            "Chateau Corner",
            "Sovereign Glow",
            "Astoria Premier",
            "Riviera Skylight",
            "Nocturne Premier",
            "Monarch Atelier",
            "Palazzo Premier",
            "Elysian Window",
            "Luminance Corner",
            "Grandeur Atrium",
            "Crown Promenade",
        ],
    },
    {
        "category": "Executive Suite",
        "prefix": "4",
        "base_price": 510.0,
        "price_step": 15.0,
        "max_guests": 3,
        "bed_type": "King Bed + Separate Living Salon",
        "size_sqft": 740,
        "image_url": "/static/images/rooms/executive-suite.jpg",
        "tag": "Executive Club Access",
        "short_desc": "Architectural two-room suite with fluted bronze doors, private study salon, and Executive Lounge privileges.",
        "facilities": [
            "Executive Lounge Access",
            "Private Study Desk",
            "Separate Living Room",
            "Complimentary Breakfast",
            "Airport Transfer Option",
            "65-inch OLED TV",
            "Rainfall & Steam Shower",
        ],
        "names": [
            "Ambassador Salon",
            "Diplomat Study",
            "Sterling Executive",
            "Vanguard Residence",
            "Consulate Suite",
            "Emerald Parlor",
            "Chancellor Wing",
            "Mayfair Salon",
            "Claridge Executive",
            "Regency Desk",
            "Astor Gallery",
            "Belmont Executive",
            "Savoy Study",
            "Carlyle Salon",
            "Stanhope Executive",
        ],
    },
    {
        "category": "Luxury Suite",
        "prefix": "5",
        "base_price": 720.0,
        "price_step": 18.0,
        "max_guests": 4,
        "bed_type": "Four-Poster Canopy King",
        "size_sqft": 960,
        "image_url": "/static/images/rooms/luxury-suite.jpg",
        "tag": "Freestanding Marble Spa",
        "short_desc": "Signature luxury suite featuring a walnut canopy bed, travertine spa bath, and dedicated butler service.",
        "facilities": [
            "Dedicated Butler Service",
            "Travertine Soaking Tub",
            "Private Dining Alcove",
            "Executive Lounge Access",
            "Bang & Olufsen Audio",
            "Walk-in Dressing Room",
            "Chauffeur Transfer",
        ],
        "names": [
            "Canopy Sanctuary",
            "Travertine Haven",
            "Versailles Gold",
            "Medici Suite",
            "Opulence Atelier",
            "Seraphina Canopy",
            "Aurelius Manor",
            "Venetian Sunset",
            "Imperial Velvet",
            "Duchess Reserve",
            "Lumina Penthouse",
            "Bourbon Heritage",
            "Ritzwood Manor",
            "Caledonia Gold",
            "Majestic Canopy",
        ],
    },
    {
        "category": "Family Room",
        "prefix": "6",
        "base_price": 420.0,
        "price_step": 14.0,
        "max_guests": 5,
        "bed_type": "Two Plush Queen Beds",
        "size_sqft": 680,
        "image_url": "/static/images/rooms/family-room.svg",
        "tag": "Connected Resort Comfort",
        "short_desc": "Generously proportioned sanctuary with dual queen beds, sunlit lounge alcove, and curated family amenities.",
        "facilities": [
            "Dual Queen Beds",
            "Kids Welcome Kit",
            "Sunlit Terrace",
            "High-Speed Wi-Fi",
            "Dual Vanity Bath",
            "Board Games & Streaming",
            "Mini Refrigerator",
        ],
        "names": [
            "Garden Pavilion",
            "Sunbeam Family",
            "Meadow Suite",
            "Palm Courtyard",
            "Carousel Residence",
            "Harbor Family",
            "Oasis Twin-Queen",
            "Kensington Family",
            "Lagoon Alcove",
            "Solarium Family",
            "Veranda Quartet",
            "Breeze Residence",
            "Seaside Family",
            "Starlight Alcove",
            "Orchard Family",
        ],
    },
    {
        "category": "Presidential Suite",
        "prefix": "7",
        "base_price": 1450.0,
        "price_step": 45.0,
        "max_guests": 6,
        "bed_type": "Master King + Guest King Suite",
        "size_sqft": 1850,
        "image_url": "/static/images/rooms/presidential-suite.svg",
        "tag": "Ultra-Luxury Penthouse",
        "short_desc": "Top-floor crown jewel with double-height salons, private wrap-around terrace, grand dining room, and 24/7 butler.",
        "facilities": [
            "24/7 Private Butler",
            "Wrap-Around Terrace",
            "Private Grand Dining",
            "Marble Fireplace",
            "Private Sauna & Jacuzzi",
            "Chauffeur Rolls-Royce Transfer",
            "Private Sommelier Cellar",
        ],
        "names": [
            "The Sovereign Crown",
            "Royal Marina Penthouse",
            "Imperial Sapphire",
            "The Grand Maharaja",
            "Elysium Sky Villa",
            "Monarch Horizon",
            "Celestial Penthouse",
            "The Windsor Reserve",
            "Gilded Olympus",
            "Sapphire Emperor",
            "The Ritzwood Crown",
            "Regal Aurora",
            "Platinum Sky Manor",
            "Diamond Bay Penthouse",
            "The Blissful Pinnacle",
        ],
    },
]

WINGS = ["Marina Wing", "Sapphire Tower", "Royal Pavilion"]
VIEWS = ["Ocean & Bay Panorama", "Illuminated City Skyline", "Botanical Courtyard & Pool"]


def _generate_floorplan_svg(room: dict[str, Any]) -> str:
    """Create a tailored architectural floorplan SVG per unique room."""
    has_living = room["size_sqft"] >= 700
    is_family = "Queen" in room["bed_type"] and "Two" in room["bed_type"]
    balcony_label = "PRIVATE SKY TERRACE" if room["size_sqft"] >= 900 else "JULIETTE BALCONY"

    bed_svg = (
        '<rect x="65" y="105" width="70" height="82" rx="4" fill="#F8F4EC" stroke="#C9A227" stroke-width="2"/>'
        '<rect x="150" y="105" width="70" height="82" rx="4" fill="#F8F4EC" stroke="#C9A227" stroke-width="2"/>'
        if is_family
        else '<rect x="95" y="102" width="104" height="90" rx="5" fill="#F8F4EC" stroke="#C9A227" stroke-width="2"/>'
        '<rect x="108" y="110" width="35" height="18" rx="3" fill="#E5DCCB"/>'
        '<rect x="151" y="110" width="35" height="18" rx="3" fill="#E5DCCB"/>'
    )

    living_svg = (
        '<rect x="275" y="95" width="175" height="125" rx="4" fill="#10284D" stroke="#C9A227" stroke-width="1.5" stroke-dasharray="4 3"/>'
        '<text x="362" y="152" text-anchor="middle" fill="#E5C86B" font-family="Georgia, serif" font-size="12">PRIVATE SALON</text>'
        '<text x="362" y="170" text-anchor="middle" fill="#CBD5E1" font-family="sans-serif" font-size="10">&amp; DINING LOUNGE</text>'
        if has_living
        else '<rect x="290" y="115" width="145" height="90" rx="4" fill="#10284D" stroke="#C9A227" stroke-width="1.2"/>'
        '<text x="362" y="164" text-anchor="middle" fill="#E5C86B" font-family="Georgia, serif" font-size="11">LOUNGE &amp; STUDY</text>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 320">
  <rect width="520" height="320" fill="#0B1D3A"/>
  <rect x="16" y="16" width="488" height="288" rx="8" fill="#0F264A" stroke="#C9A227" stroke-width="1.5"/>
  <text x="36" y="46" fill="#C9A227" font-family="Georgia, serif" font-size="14" font-weight="bold">{room['room_id']} — {room['room_name'].upper()}</text>
  <text x="484" y="46" text-anchor="end" fill="#E2E8F0" font-family="sans-serif" font-size="11">{room['size_sqft']} SQ FT • FLOOR {room['floor']}</text>
  <rect x="36" y="62" width="448" height="196" rx="4" fill="#09172E" stroke="#475569" stroke-width="1.5"/>
  <line x1="255" y1="62" x2="255" y2="258" stroke="#475569" stroke-width="1.5" stroke-dasharray="5 4"/>
  {bed_svg}
  <text x="145" y="218" text-anchor="middle" fill="#F8F4EC" font-family="sans-serif" font-size="10">{room['bed_type'].upper()}</text>
  {living_svg}
  <rect x="36" y="264" width="448" height="24" rx="3" fill="#16325C" stroke="#C9A227" stroke-width="1"/>
  <text x="260" y="280" text-anchor="middle" fill="#F8F4EC" font-family="sans-serif" font-size="10" letter-spacing="1.5">{balcony_label} • {room['view'].upper()}</text>
</svg>"""


def _ensure_floorplan_file(room: dict[str, Any]) -> str:
    floorplans_dir = os.path.join(os.path.dirname(Config.UPLOAD_FOLDER), "floorplans")
    os.makedirs(floorplans_dir, exist_ok=True)
    filename = f"{room['room_id']}.svg"
    filepath = os.path.join(floorplans_dir, filename)
    if not os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as handle:
            handle.write(_generate_floorplan_svg(room))
    return f"/static/images/floorplans/{filename}"


def seed_all_if_empty() -> None:
    """Populate initial luxury rooms (105), users, staff, bookings, and content if empty."""
    existing_rooms = db_service.list_rooms()
    if len(existing_rooms) < 100:
        existing_ids = {r["room_id"] for r in existing_rooms}
        for spec in CATEGORY_SPECS:
            floor = int(spec["prefix"])
            for idx, title in enumerate(spec["names"], start=1):
                room_id = f"BA-{floor}{idx:02d}"
                if room_id in existing_ids:
                    continue
                wing = WINGS[(idx + floor) % len(WINGS)]
                view = VIEWS[(idx * 2 + floor) % len(VIEWS)]
                price = round(spec["base_price"] + (idx - 1) * spec["price_step"], 2)
                # Keep almost all available, mark a realistic sample occupied/maintenance
                status = "Available"
                if room_id in {"BA-104", "BA-208", "BA-403", "BA-502"}:
                    status = "Occupied"
                elif room_id in {"BA-115", "BA-314"}:
                    status = "Maintenance"

                room = {
                    "room_id": room_id,
                    "room_name": f"{title} {spec['category'].split()[0]}",
                    "category": spec["category"],
                    "price_per_night": price,
                    "max_guests": spec["max_guests"],
                    "bed_type": spec["bed_type"],
                    "size_sqft": spec["size_sqft"] + (idx % 4) * 15,
                    "floor": floor,
                    "wing": wing,
                    "view": view,
                    "tag": spec["tag"],
                    "image_url": spec["image_url"],
                    "description": (
                        f"{spec['short_desc']} Located on Floor {floor} of the {wing} "
                        f"with {view.lower()}, curated specifically for discerning travelers."
                    ),
                    "facilities": spec["facilities"],
                    "availability_status": status,
                    "rating": round(4.7 + ((idx % 4) * 0.08), 2),
                }
                room["floorplan_url"] = _ensure_floorplan_file(room)
                db_service.create_room(room)
    else:
        # Ensure floorplan files exist on disk even if DB was pre-populated
        for room in existing_rooms:
            if not room.get("floorplan_url"):
                url = _ensure_floorplan_file(room)
                db_service.update_room(room["room_id"], {"floorplan_url": url})

    # Seed default users (Guest, Staff, Admin)
    if not db_service.list_users():
        demo_users = [
            {
                "user_id": "USR-GUEST01",
                "full_name": "Eleanor Vance",
                "email": "guest@blissfulabodes.com",
                "phone": "+1 (212) 555-0142",
                "address": "420 Park Avenue, New York, NY",
                "role": "Guest",
                "password_hash": generate_password_hash("Guest@2026"),
                "loyalty_tier": "Gold Sovereign",
            },
            {
                "user_id": "USR-STAFF01",
                "full_name": "Julian Mercer",
                "email": "staff@blissfulabodes.com",
                "phone": "+1 (212) 555-0188",
                "address": "777 Sapphire Boulevard, New York, NY",
                "role": "Staff",
                "password_hash": generate_password_hash("Staff@2026"),
                "loyalty_tier": "Concierge Lead",
            },
            {
                "user_id": "USR-ADMIN01",
                "full_name": "Victoria Sterling",
                "email": "admin@blissfulabodes.com",
                "phone": "+1 (212) 555-0100",
                "address": "777 Sapphire Boulevard, New York, NY",
                "role": "Administrator",
                "password_hash": generate_password_hash("Admin@2026"),
                "loyalty_tier": "Managing Director",
            },
            {
                "user_id": "USR-VIP02",
                "full_name": "Alexander Kensington",
                "email": "alex.k@example.com",
                "phone": "+44 20 7946 0921",
                "address": "14 Belgrave Square, London",
                "role": "Guest",
                "password_hash": generate_password_hash("Guest@2026"),
                "loyalty_tier": "Platinum Reserve",
            },
            {
                "user_id": "USR-VIP03",
                "full_name": "Isabella Rossi",
                "email": "isabella.r@example.com",
                "phone": "+39 06 555 0192",
                "address": "Via Condotti 28, Rome",
                "role": "Guest",
                "password_hash": generate_password_hash("Guest@2026"),
                "loyalty_tier": "Gold Sovereign",
            },
            {
                "user_id": "USR-VIP04",
                "full_name": "Liam O'Connor",
                "email": "liam.o@example.com",
                "phone": "+1 (312) 555-0177",
                "address": "840 N Michigan Ave, Chicago, IL",
                "role": "Guest",
                "password_hash": generate_password_hash("Guest@2026"),
                "loyalty_tier": "Silver Elite",
            },
        ]
        for user in demo_users:
            db_service.create_user(user)

    # Seed Staff directory
    if not db_service.list_staff():
        staff_records = [
            {"staff_id": "STF-101", "full_name": "Julian Mercer", "email": "staff@blissfulabodes.com", "department": "Front Desk", "position": "Chief Concierge", "shift": "Morning (07:00 - 15:00)", "status": "Active"},
            {"staff_id": "STF-102", "full_name": "Camille Laurent", "email": "camille.l@blissfulabodes.com", "department": "Guest Relations", "position": "VIP Butler Lead", "shift": "Afternoon (13:00 - 21:00)", "status": "Active"},
            {"staff_id": "STF-103", "full_name": "Marcus Thorne", "email": "marcus.t@blissfulabodes.com", "department": "Housekeeping", "position": "Executive Housekeeper", "shift": "Morning (06:30 - 14:30)", "status": "Active"},
            {"staff_id": "STF-104", "full_name": "Sophia Chen", "email": "sophia.c@blissfulabodes.com", "department": "Front Desk", "position": "Night Auditor", "shift": "Night (22:00 - 06:00)", "status": "Active"},
            {"staff_id": "STF-105", "full_name": "Arthur Pendelton", "email": "arthur.p@blissfulabodes.com", "department": "Management", "position": "Operations Manager", "shift": "Day (09:00 - 18:00)", "status": "Active"},
            {"staff_id": "STF-106", "full_name": "Nadia Al-Mansoor", "email": "nadia.a@blissfulabodes.com", "department": "Spa & Wellness", "position": "Wellness Director", "shift": "Day (08:00 - 17:00)", "status": "Active"},
        ]
        for member in staff_records:
            db_service.create_staff(member)

    # Seed realistic sample bookings for rich dashboards & analytics
    if not db_service.list_bookings():
        today = date.today()
        sample_bookings = [
            {
                "booking_id": "BK-BA90101",
                "user_id": "USR-GUEST01",
                "guest_name": "Eleanor Vance",
                "guest_email": "guest@blissfulabodes.com",
                "guest_phone": "+1 (212) 555-0142",
                "room_id": "BA-501",
                "room_name": "Canopy Sanctuary Luxury",
                "room_category": "Luxury Suite",
                "check_in": (today + timedelta(days=10)).isoformat(),
                "check_out": (today + timedelta(days=13)).isoformat(),
                "nights": 3,
                "guests": 2,
                "price_per_night": 720.0,
                "room_subtotal": 2160.0,
                "taxes": 259.2,
                "service_charge": 108.0,
                "resort_fee": 75.0,
                "discount_amount": 0.0,
                "total_amount": 2602.2,
                "status": "Confirmed",
                "payment_status": "Paid",
                "payment_method": "Visa •••• 4242",
                "special_requests": "High floor champagne welcome on arrival.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
            },
            {
                "booking_id": "BK-BA90102",
                "user_id": "USR-GUEST01",
                "guest_name": "Eleanor Vance",
                "guest_email": "guest@blissfulabodes.com",
                "guest_phone": "+1 (212) 555-0142",
                "room_id": "BA-302",
                "room_name": "Belvedere Glass Premium",
                "room_category": "Premium Room",
                "check_in": (today - timedelta(days=25)).isoformat(),
                "check_out": (today - timedelta(days=22)).isoformat(),
                "nights": 3,
                "guests": 2,
                "price_per_night": 372.0,
                "room_subtotal": 1116.0,
                "taxes": 133.92,
                "service_charge": 55.8,
                "resort_fee": 75.0,
                "discount_amount": 0.0,
                "total_amount": 1380.72,
                "status": "Checked-Out",
                "payment_status": "Paid",
                "payment_method": "Amex •••• 1004",
                "special_requests": "Feather-free pillows.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
            },
            {
                "booking_id": "BK-BA90103",
                "user_id": "USR-GUEST01",
                "guest_name": "Eleanor Vance",
                "guest_email": "guest@blissfulabodes.com",
                "guest_phone": "+1 (212) 555-0142",
                "room_id": "BA-403",
                "room_name": "Sterling Executive Executive",
                "room_category": "Executive Suite",
                "check_in": (today - timedelta(days=1)).isoformat(),
                "check_out": (today + timedelta(days=2)).isoformat(),
                "nights": 3,
                "guests": 2,
                "price_per_night": 540.0,
                "room_subtotal": 1620.0,
                "taxes": 194.4,
                "service_charge": 81.0,
                "resort_fee": 75.0,
                "discount_amount": 0.0,
                "total_amount": 1970.4,
                "status": "Checked-In",
                "payment_status": "Paid",
                "payment_method": "Mastercard •••• 8891",
                "special_requests": "Late checkout request.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(),
            },
            {
                "booking_id": "BK-BA90104",
                "user_id": "USR-VIP02",
                "guest_name": "Alexander Kensington",
                "guest_email": "alex.k@example.com",
                "guest_phone": "+44 20 7946 0921",
                "room_id": "BA-701",
                "room_name": "The Sovereign Crown Presidential",
                "room_category": "Presidential Suite",
                "check_in": (today + timedelta(days=5)).isoformat(),
                "check_out": (today + timedelta(days=9)).isoformat(),
                "nights": 4,
                "guests": 4,
                "price_per_night": 1450.0,
                "room_subtotal": 5800.0,
                "taxes": 696.0,
                "service_charge": 290.0,
                "resort_fee": 100.0,
                "discount_amount": 0.0,
                "total_amount": 6886.0,
                "status": "Confirmed",
                "payment_status": "Paid",
                "payment_method": "Wire / Corporate Card",
                "special_requests": "Rolls-Royce airport arrival at JFK.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(),
            },
            {
                "booking_id": "BK-BA90105",
                "user_id": "USR-VIP03",
                "guest_name": "Isabella Rossi",
                "guest_email": "isabella.r@example.com",
                "guest_phone": "+39 06 555 0192",
                "room_id": "BA-601",
                "room_name": "Garden Pavilion Family",
                "room_category": "Family Room",
                "check_in": (today - timedelta(days=14)).isoformat(),
                "check_out": (today - timedelta(days=10)).isoformat(),
                "nights": 4,
                "guests": 4,
                "price_per_night": 420.0,
                "room_subtotal": 1680.0,
                "taxes": 201.6,
                "service_charge": 84.0,
                "resort_fee": 100.0,
                "discount_amount": 0.0,
                "total_amount": 2065.6,
                "status": "Checked-Out",
                "payment_status": "Paid",
                "payment_method": "Visa •••• 3319",
                "special_requests": "Crib and connecting balcony doors.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=45)).isoformat(),
            },
            {
                "booking_id": "BK-BA90106",
                "user_id": "USR-VIP04",
                "guest_name": "Liam O'Connor",
                "guest_email": "liam.o@example.com",
                "guest_phone": "+1 (312) 555-0177",
                "room_id": "BA-208",
                "room_name": "Aurora Overlook Deluxe",
                "room_category": "Deluxe Room",
                "check_in": (today - timedelta(days=1)).isoformat(),
                "check_out": (today + timedelta(days=3)).isoformat(),
                "nights": 4,
                "guests": 2,
                "price_per_night": 335.0,
                "room_subtotal": 1340.0,
                "taxes": 160.8,
                "service_charge": 67.0,
                "resort_fee": 100.0,
                "discount_amount": 0.0,
                "total_amount": 1667.8,
                "status": "Checked-In",
                "payment_status": "Paid",
                "payment_method": "Visa •••• 9910",
                "special_requests": "Quiet high floor away from elevator.",
                "created_at": (datetime.now(timezone.utc) - timedelta(days=60)).isoformat(),
            },
        ]
        for booking in sample_bookings:
            db_service.create_booking(booking)

    # Seed editable Website Content & Room Category metadata
    if not db_service.get_content("homepage"):
        db_service.set_content(
            "homepage",
            {
                "hero_title": "Welcome to Blissful Abodes",
                "hero_subtitle": "Experience Luxury. Discover Comfort.",
                "hero_description": (
                    "An icon of coastal architectural poise featuring 105 bespoke rooms and sky penthouses, "
                    "curated private dining, and effortless cloud-powered hospitality."
                ),
                "about_headline": "Five-Star Sanctuary Crafted for Modern Connoisseurs",
                "about_text": (
                    "Set along the Marina Bay promenade, Blissful Abodes blends timeless maritime heritage "
                    "with contemporary sanctuary design. Every suite is calibrated for restorative quiet, "
                    "warm alabaster textures, and panoramic waterfront serenity."
                ),
                "special_offer_banner": "Winter Sanctuary Privilege: Save 15% on Executive & Presidential Stays of 3+ Nights with Code BLISS15.",
            },
        )

    if not db_service.get_content("categories"):
        categories_meta = [
            {
                "name": spec["category"],
                "starting_price": spec["base_price"],
                "max_guests": spec["max_guests"],
                "bed_type": spec["bed_type"],
                "image_url": spec["image_url"],
                "tagline": spec["tag"],
                "description": spec["short_desc"],
            }
            for spec in CATEGORY_SPECS
        ]
        db_service.set_content("categories", {"items": categories_meta})

    if not db_service.list_notifications():
        db_service.log_notification(
            "ADMIN",
            "Blissful Abodes Cloud Platform Initialized",
            "105 luxury hotel suites, DynamoDB schemas, and AWS SNS alert channels are online.",
            channel="System",
            status="Active",
        )
