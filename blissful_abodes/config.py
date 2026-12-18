"""Application configuration for Blissful Abodes Hotel Booking System."""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base configuration loaded from environment variables."""

    APP_NAME = "BLISSFUL ABODES"
    TAGLINE = "Experience Luxury. Discover Comfort."
    HOTEL_ADDRESS = "777 Sapphire Boulevard, Marina Bay District, New York, NY 10001"
    HOTEL_PHONE = "+1 (800) 555-0199"
    HOTEL_EMAIL = "concierge@blissfulabodes.com"

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-fallback-change-in-production-blissful-abodes-2026")
    WTF_CSRF_ENABLED = _as_bool(os.environ.get("WTF_CSRF_ENABLED"), True)
    WTF_CSRF_TIME_LIMIT = 3600

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.environ.get("SESSION_COOKIE_SECURE"), False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # Database backend (local JSON DynamoDB-compatible store or real AWS DynamoDB)
    USE_LOCAL_DB = _as_bool(os.environ.get("USE_LOCAL_DB"), True)
    LOCAL_DATA_DIR = os.path.join(
        BASE_DIR, os.environ.get("LOCAL_DATA_DIR", "instance/local_db")
    )

    # AWS DynamoDB
    AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
    DYNAMODB_TABLE_PREFIX = os.environ.get("DYNAMODB_TABLE_PREFIX", "BlissfulAbodes_")
    DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None

    # Table names
    USERS_TABLE = f"{DYNAMODB_TABLE_PREFIX}Users"
    ROOMS_TABLE = f"{DYNAMODB_TABLE_PREFIX}Rooms"
    BOOKINGS_TABLE = f"{DYNAMODB_TABLE_PREFIX}Bookings"
    STAFF_TABLE = f"{DYNAMODB_TABLE_PREFIX}Staff"
    NOTIFICATIONS_TABLE = f"{DYNAMODB_TABLE_PREFIX}Notifications"
    CONTENT_TABLE = f"{DYNAMODB_TABLE_PREFIX}SiteContent"

    # AWS SNS
    SNS_ENABLED = _as_bool(os.environ.get("SNS_ENABLED"), False)
    SNS_GUEST_TOPIC_ARN = os.environ.get("SNS_GUEST_TOPIC_ARN", "")
    SNS_STAFF_TOPIC_ARN = os.environ.get("SNS_STAFF_TOPIC_ARN", "")
    SNS_ADMIN_TOPIC_ARN = os.environ.get("SNS_ADMIN_TOPIC_ARN", "")

    # Pricing & Taxes
    TAX_RATE = float(os.environ.get("TAX_RATE", "0.12"))
    SERVICE_CHARGE_RATE = float(os.environ.get("SERVICE_CHARGE_RATE", "0.05"))
    RESORT_FEE_PER_NIGHT = float(os.environ.get("RESORT_FEE_PER_NIGHT", "25.00"))
    CURRENCY_SYMBOL = os.environ.get("CURRENCY_SYMBOL", "$")
    CURRENCY_CODE = os.environ.get("CURRENCY_CODE", "USD")

    # Uploads
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "5")) * 1024 * 1024
    UPLOAD_FOLDER = os.path.join(
        BASE_DIR, os.environ.get("UPLOAD_FOLDER", "static/images/uploads")
    )
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Canonical Room Categories
    ROOM_CATEGORIES = [
        "Standard Room",
        "Deluxe Room",
        "Premium Room",
        "Executive Suite",
        "Luxury Suite",
        "Family Room",
        "Presidential Suite",
    ]
