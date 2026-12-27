"""Blueprint registry."""

from .admin import admin_bp  # noqa: F401
from .admin_ai import admin_ai_bp  # noqa: F401
from .ai import ai_bp  # noqa: F401
from .auth import auth_bp  # noqa: F401
from .bootstrap import bootstrap_bp  # noqa: F401
from .equipment import admin_equipment_bp, equipment_bp  # noqa: F401
from .features import features_bp  # noqa: F401
from .listings import listings_bp  # noqa: F401
from .messages import messages_bp  # noqa: F401
from .reports import reports_bp  # noqa: F401
from .requests import requests_bp  # noqa: F401
from .wishlist import wishlist_bp  # noqa: F401

__all__ = [
    "admin_bp",
    "admin_ai_bp",
    "ai_bp",
    "auth_bp",
    "bootstrap_bp",
    "equipment_bp",
    "admin_equipment_bp",
    "features_bp",
    "listings_bp",
    "messages_bp",
    "reports_bp",
    "requests_bp",
    "wishlist_bp",
]
