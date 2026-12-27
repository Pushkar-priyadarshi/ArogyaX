"""Configuration loaded from environment variables, targeting MySQL 8."""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

# Load backend/.env first, then project root .env (without overriding real env vars).
load_dotenv(BACKEND_DIR / ".env", override=False)
load_dotenv(PROJECT_DIR / ".env", override=False)


def build_mysql_uri(
    host=None,
    port=None,
    user=None,
    password=None,
    database=None,
    driver=None,
):
    """Construct a safe SQLAlchemy MySQL URL (handles special characters in passwords)."""
    chosen_driver = (driver or os.environ.get("MYSQL_DRIVER", "pymysql")).strip().lower()
    if chosen_driver not in ("pymysql", "mysqlconnector"):
        chosen_driver = "pymysql"
    resolved_port = int(port if port is not None else (os.environ.get("MYSQL_PORT") or 3306))
    return URL.create(
        drivername=f"mysql+{chosen_driver}",
        username=user if user is not None else os.environ.get("MYSQL_USER", "arogyax_app"),
        password=password if password is not None else os.environ.get("MYSQL_PASSWORD", ""),
        host=host if host is not None else os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=resolved_port,
        database=database if database is not None else os.environ.get("MYSQL_DATABASE", "arogyax"),
        query={"charset": "utf8mb4"},
    )


def _default_uri():
    explicit = os.environ.get("AROGYAX_DATABASE_URI", "").strip()
    if explicit:
        return explicit
    if os.environ.get("AROGYAX_DB_BACKEND", "mysql").strip().lower() == "sqlite":
        return f"sqlite:///{(BACKEND_DIR / 'arogyax_dev.db').as_posix()}"
    return build_mysql_uri().render_as_string(hide_password=False)


def _engine_options(uri):
    if str(uri).startswith("mysql"):
        return {
            "pool_pre_ping": True,
            "pool_recycle": 280,
            "pool_size": int(os.environ.get("MYSQL_POOL_SIZE", "10")),
            "max_overflow": int(os.environ.get("MYSQL_MAX_OVERFLOW", "20")),
        }
    return {"pool_pre_ping": True}


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or "dev-only-insecure-secret-key-change-me-32b"
    SQLALCHEMY_DATABASE_URI = _default_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _engine_options(SQLALCHEMY_DATABASE_URI)

    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or SECRET_KEY
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_ACCESS_COOKIE_NAME = "arogyax_access"
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_COOKIE_SECURE = os.environ.get("AROGYAX_COOKIE_SECURE", "false").lower() == "true"
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_HTTPONLY = True
    JWT_SESSION_COOKIE = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    JWT_ERROR_MESSAGE_KEY = "error"

    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER") or str(BACKEND_DIR / "uploads")
    AI_MODELS_FOLDER = os.environ.get("AI_MODELS_FOLDER") or str(BACKEND_DIR / "ai_models")
    FRONTEND_DIR = str(PROJECT_DIR)
    SERVE_FRONTEND = os.environ.get("AROGYAX_SERVE_FRONTEND", "true").lower() == "true"
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "").strip()
    SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    SMTP_PORT = int(os.environ.get("SMTP_PORT") or 465)
    SMTP_USER = os.environ.get("SMTP_USER", "").strip()
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "").strip()
    SMTP_FROM = os.environ.get("SMTP_FROM", "").strip()
    OTP_EXPIRY_MINUTES = int(os.environ.get("OTP_EXPIRY_MINUTES") or 10)
    AROGYAX_ENABLE_SCHEDULER = os.environ.get("AROGYAX_ENABLE_SCHEDULER", "false").lower() == "true"
    MAX_CONTENT_LENGTH = 26 * 1024 * 1024  # 5 images x 5 MB + form overhead
    MAX_IMAGES_PER_LISTING = 5
    MIN_IMAGES_PER_LISTING = 4
    MAX_IMAGE_BYTES = 5 * 1024 * 1024
    ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
    MAX_EQUIPMENT_FILE_BYTES = int(os.environ.get("MAX_EQUIPMENT_FILE_BYTES") or 15 * 1024 * 1024)
    # Demo technician password is only used by seed.py; never trust client scores or roles.
    EQUIPMENT_DEFAULT_VALIDITY_DAYS = int(os.environ.get("EQUIPMENT_DEFAULT_VALIDITY_DAYS") or 180)

    CORS_ORIGINS = [
        o.strip()
        for o in os.environ.get(
            "CORS_ORIGINS",
            "http://127.0.0.1:5000,http://localhost:5000,http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:8123,http://localhost:8123",
        ).split(",")
        if o.strip()
    ]
    CORS_SUPPORTS_CREDENTIALS = True

    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_AUTH = os.environ.get("RATELIMIT_AUTH", "12 per minute")
    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "300 per minute")
