"""Community tables: handover confirmation, reviews, verification docs and saved searches."""

from ..extensions import db
from .user import utcnow


class Handover(db.Model):
    """Pickup handover for an accepted equipment request, confirmed by both sides with a code."""

    __tablename__ = "handovers"

    id = db.Column(db.String(64), primary_key=True)
    request_id = db.Column(db.String(64), db.ForeignKey("equipment_requests.id"), nullable=False, unique=True, index=True)
    code = db.Column(db.String(12), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="PENDING")  # PENDING | COMPLETED | CANCELLED
    recipient_confirmed_at = db.Column(db.DateTime, nullable=True)
    seller_confirmed_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    request = db.relationship("EquipmentRequest", back_populates="handover")

    def to_client(self):
        return {
            "id": self.id,
            "requestId": self.request_id,
            "code": self.code,
            "status": self.status,
            "recipientConfirmed": self.recipient_confirmed_at is not None,
            "sellerConfirmed": self.seller_confirmed_at is not None,
            "completedAt": self.completed_at.isoformat() if self.completed_at else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class Review(db.Model):
    """Rating and comment left by one participant of a completed request for the other."""

    __tablename__ = "reviews"

    id = db.Column(db.String(64), primary_key=True)
    request_id = db.Column(db.String(64), db.ForeignKey("equipment_requests.id"), nullable=False, index=True)
    reviewer_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    reviewee_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False, default=5)
    comment = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    reviewer = db.relationship("User", foreign_keys=[reviewer_id], lazy="select")

    __table_args__ = (
        db.UniqueConstraint("request_id", "reviewer_id", name="uq_review_request_reviewer"),
    )

    def to_client(self):
        return {
            "id": self.id,
            "requestId": self.request_id,
            "reviewerId": self.reviewer_id,
            "revieweeId": self.reviewee_id,
            "rating": self.rating,
            "comment": self.comment,
            "reviewerName": self.reviewer.full_name if self.reviewer else "",
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class VerificationRequest(db.Model):
    """Seller / NGO verification document uploaded for Administrator review."""

    __tablename__ = "verification_requests"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    doc_type = db.Column(db.String(40), nullable=False, default="OTHER")
    doc_path = db.Column(db.String(400), nullable=False)
    note = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="PENDING", index=True)  # PENDING | APPROVED | REJECTED
    admin_notes = db.Column(db.Text, nullable=False, default="")
    reviewed_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id], lazy="select")

    def to_client(self, include_user=False):
        data = {
            "id": self.id,
            "userId": self.user_id,
            "docType": self.doc_type,
            "docUrl": f"/api/uploads/{self.doc_path}",
            "note": self.note,
            "status": self.status,
            "adminNotes": self.admin_notes,
            "reviewedAt": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
        if include_user and self.user:
            data["userName"] = self.user.full_name
            data["userCode"] = self.user.user_id
            data["userEmail"] = self.user.email
            data["userVerified"] = bool(self.user.is_verified)
        return data


class SavedSearch(db.Model):
    """A named set of browse filters that sends alerts when a new listing matches."""

    __tablename__ = "saved_searches"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False, default="")
    filters_json = db.Column(db.Text, nullable=False, default="{}")
    alerts_enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        import json

        try:
            filters = json.loads(self.filters_json or "{}")
        except ValueError:
            filters = {}
        return {
            "id": self.id,
            "userId": self.user_id,
            "name": self.name,
            "filters": filters if isinstance(filters, dict) else {},
            "alertsEnabled": bool(self.alerts_enabled),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
