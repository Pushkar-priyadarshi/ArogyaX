"""Password hashing and identifier generation."""

import secrets
import uuid

from werkzeug.security import check_password_hash, generate_password_hash


def optional_identity():
    """JWT identity or None - tolerates stale/expired cookies on optional-auth routes."""
    from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

    try:
        verify_jwt_in_request(optional=True)
        return get_jwt_identity()
    except Exception:
        return None


def require_active_user(allow_suspended=False):
    """Return (user, None) for an authenticated user, or (None, error_response)."""
    from flask import jsonify
    from flask_jwt_extended import get_jwt_identity

    from ..extensions import db
    from ..models import User

    identity = get_jwt_identity()
    user = db.session.get(User, identity) if identity else None
    if not user:
        return None, (jsonify({"error": "Session user no longer exists. Please sign in again."}), 401)
    if not allow_suspended and user.is_suspended:
        return None, (jsonify({"error": "Your account is currently suspended."}), 403)
    return user, None


def hash_password(password):
    return generate_password_hash(password, method="scrypt") if _has_scrypt() else generate_password_hash(password)


def _has_scrypt():
    try:
        import hashlib

        hashlib.scrypt(b"probe", salt=b"s", n=2, r=1, p=1)
        return True
    except Exception:
        return False


def verify_password(password_hash, password):
    try:
        return check_password_hash(password_hash, password)
    except ValueError:
        return False


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def new_code(prefix):
    return f"{prefix}-{secrets.token_hex(4).upper()}"


def make_human_user_id(prefix, city, exists):
    letters = "".join(ch for ch in (city or "") if ch.isalpha())[:3].upper() or "IND"
    for _ in range(50):
        candidate = f"{prefix}-{letters}-{secrets.randbelow(9000) + 1000}"
        if not exists(candidate):
            return candidate
    return f"{prefix}-{letters}-{secrets.token_hex(2).upper()}"
