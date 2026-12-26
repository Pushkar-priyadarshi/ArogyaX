"""Equipment requests and wishlists."""

from ..extensions import db
from .user import utcnow

REQUEST_STATUSES = ("PENDING", "ACCEPTED", "REJECTED", "CANCELLED", "COMPLETED")

# Allowed status transitions, enforced server-side.
REQUEST_TRANSITIONS = {
    "PENDING": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"COMPLETED"},
    "REJECTED": set(),
    "CANCELLED": set(),
    "COMPLETED": set(),
}


class EquipmentRequest(db.Model):
    __tablename__ = "equipment_requests"

    id = db.Column(db.String(64), primary_key=True)
    request_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, index=True)
    recipient_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    seller_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.Enum(*REQUEST_STATUSES, name="request_status"), nullable=False, default="PENDING", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    listing = db.relationship("Listing", lazy="select")
    recipient = db.relationship("User", foreign_keys=[recipient_id], lazy="select")
    seller = db.relationship("User", foreign_keys=[seller_id], lazy="select")
    handover = db.relationship(
        "Handover", back_populates="request", uselist=False, lazy="select", cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.Index("ix_request_listing_recipient", "listing_id", "recipient_id"),
    )

    def to_client(self):
        return {
            "id": self.id,
            "listingId": self.listing_id,
            "requesterId": self.recipient_id,
            "sellerId": self.seller_id,
            "message": self.message,
            "status": self.status,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "requester": self.recipient.public_profile() if self.recipient else None,
            "listingTitle": self.listing.title if self.listing else "",
            "handover": self.handover.to_client() if self.handover else None,
        }


class Wishlist(db.Model):
    __tablename__ = "wishlists"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    listing = db.relationship("Listing", lazy="select")

    __table_args__ = (
        db.UniqueConstraint("user_id", "listing_id", name="uq_wishlist_user_listing"),
    )

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "listingId": self.listing_id,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
