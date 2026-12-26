"""Conversations, messages and user notifications."""

from ..extensions import db
from .user import utcnow


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.String(64), primary_key=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, index=True)
    participant_a = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    participant_b = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    listing = db.relationship("Listing", lazy="select")

    __table_args__ = (
        db.UniqueConstraint("listing_id", "participant_a", "participant_b", name="uq_conversation_triple"),
    )

    def other_than(self, user_id):
        return self.participant_b if self.participant_a == user_id else self.participant_a

    def to_client(self):
        return {
            "id": self.id,
            "listingId": self.listing_id,
            "participantA": self.participant_a,
            "participantB": self.participant_b,
            "listingTitle": self.listing.title if self.listing else "",
        }


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.String(64), primary_key=True)
    conversation_id = db.Column(db.String(64), db.ForeignKey("conversations.id"), nullable=False, index=True)
    sender_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    receiver_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=True, index=True)
    request_id = db.Column(db.String(64), db.ForeignKey("equipment_requests.id"), nullable=True)
    message_text = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    conversation = db.relationship("Conversation", lazy="select")

    def to_client(self):
        return {
            "id": self.id,
            "conversationId": self.conversation_id,
            "senderId": self.sender_id,
            "receiverId": self.receiver_id,
            "content": self.message_text,
            "isRead": bool(self.is_read),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    type = db.Column(db.String(48), nullable=False, default="INFO")
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False, default="")
    link = db.Column(db.String(80), nullable=False, default="")
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "link": self.link,
            "isRead": bool(self.is_read),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
