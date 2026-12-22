import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = FLASK_ENV != "production"
    PORT = int(os.getenv("PORT", "5000"))

    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower()
    DATA_DIR = BASE_DIR / "data"

    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
    DDB_USERS_TABLE = os.getenv("DDB_USERS_TABLE", "BlissfulAbodesUsers")
    DDB_ROOMS_TABLE = os.getenv("DDB_ROOMS_TABLE", "BlissfulAbodesRooms")
    DDB_BOOKINGS_TABLE = os.getenv("DDB_BOOKINGS_TABLE", "BlissfulAbodesBookings")
    DDB_OCCUPANCY_TABLE = os.getenv("DDB_OCCUPANCY_TABLE", "BlissfulAbodesOccupancy")

    SNS_ENABLED = _bool(os.getenv("SNS_ENABLED"), False)
    SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "").strip()
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:5000").rstrip("/")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = FLASK_ENV == "production"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7
