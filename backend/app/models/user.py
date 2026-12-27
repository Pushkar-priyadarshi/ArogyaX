"""User accounts and email OTP challenges."""

from datetime import datetime, timezone
from pathlib import Path

from ..extensions import db


def utcnow():
    """Return naive UTC datetime for consistent MySQL DATETIME and SQLite comparisons."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(32), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    google_sub = db.Column(db.String(128), unique=True, nullable=True, index=True)
    auth_provider = db.Column(db.String(24), nullable=False, default="LOCAL")
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    phone = db.Column(db.String(24), nullable=False, default="")
    account_type = db.Column(
        db.Enum("INDIVIDUAL", "ORGANISATION", "NGO", name="account_type"),
        nullable=False,
        default="INDIVIDUAL",
    )
    role = db.Column(db.Enum("USER", "ADMIN", "TECHNICIAN", name="user_role"), nullable=False, default="USER")
    organisation_name = db.Column(db.String(160), nullable=False, default="")
    address = db.Column(db.String(255), nullable=False, default="")
    city = db.Column(db.String(80), nullable=False, default="", index=True)
    state = db.Column(db.String(80), nullable=False, default="", index=True)
    pincode = db.Column(db.String(10), nullable=False, default="")
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    is_suspended = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    listings = db.relationship("Listing", back_populates="seller", lazy="select")

    def rating_summary(self):
        """Average rating and review count from completed-handover reviews."""
        from sqlalchemy import func, select

        from ..extensions import db
        from .community import Review

        row = db.session.execute(
            select(func.avg(Review.rating), func.count(Review.id)).where(Review.reviewee_id == self.id)
        ).one()
        average = round(float(row[0]), 1) if row[0] is not None else 0.0
        return average, int(row[1] or 0)

    def public_profile(self):
        rating_average, rating_count = self.rating_summary()
        return {
            "id": self.id,
            "userId": self.user_id,
            "name": self.full_name,
            "userType": self.account_type,
            "role": self.role,
            "city": self.city,
            "state": self.state,
            "isVerified": bool(self.is_verified),
            "isActive": not bool(self.is_suspended),
            "ratingAverage": rating_average,
            "ratingCount": rating_count,
        }

    def avatar_url(self):
        """Return the URL of the uploaded profile photo, or an empty string."""
        try:
            from flask import current_app, has_app_context

            if not has_app_context():
                return ""
            root = Path(current_app.config["UPLOAD_FOLDER"]) / "avatars"
            safe_id = "".join(ch for ch in str(self.id) if ch.isalnum() or ch in "-_")[:64]
            for ext in (".jpg", ".png", ".webp"):
                candidate = root / f"{safe_id}{ext}"
                if candidate.is_file():
                    return f"/api/uploads/avatars/{safe_id}{ext}?v={int(candidate.stat().st_mtime)}"
        except Exception:
            pass
        return ""

    def to_client(self):
        profile = self.public_profile()
        profile.update(
            {
                "avatarUrl": self.avatar_url(),
                "email": self.email,
                "authProvider": self.auth_provider,
                "emailVerified": bool(self.email_verified),
                "mobile": self.phone,
                "organisationName": self.organisation_name,
                "address": self.address,
                "pincode": self.pincode,
                "createdAt": self.created_at.isoformat() if self.created_at else None,
            }
        )
        return profile


class EmailOtpChallenge(db.Model):
    """Short-lived 6-digit email OTP challenge issued after Google OAuth verification."""

    __tablename__ = "email_otp_challenges"

    id = db.Column(db.String(64), primary_key=True)
    email = db.Column(db.String(190), nullable=False, index=True)
    google_sub = db.Column(db.String(128), nullable=False)
    full_name = db.Column(db.String(120), nullable=False, default="")
    portal = db.Column(db.String(24), nullable=False, default="recipient")
    otp_hash = db.Column(db.String(255), nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=5)
    expires_at = db.Column(db.DateTime, nullable=False)
    last_sent_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    consumed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
