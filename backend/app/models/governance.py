"""Safety reports and administrator audit trail."""

from ..extensions import db
from .user import utcnow

REPORT_STATUSES = ("OPEN", "RESOLVED")


class SafetyReport(db.Model):
    __tablename__ = "safety_reports"

    id = db.Column(db.String(64), primary_key=True)
    reporter_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    reported_user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, index=True)
    reason = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.Enum(*REPORT_STATUSES, name="report_status"), nullable=False, default="OPEN", index=True)
    admin_notes = db.Column(db.Text, nullable=False, default="")
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    listing = db.relationship("Listing", lazy="select")
    reporter = db.relationship("User", foreign_keys=[reporter_id], lazy="select")

    def to_client(self):
        return {
            "id": self.id,
            "reporterId": self.reporter_id,
            "reportedUserId": self.reported_user_id,
            "listingId": self.listing_id,
            "reason": self.reason,
            "description": self.description,
            "status": self.status,
            "actionTaken": self.admin_notes,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "listingTitle": self.listing.title if self.listing else "",
            "reporterName": self.reporter.full_name if self.reporter else "",
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.String(64), primary_key=True)
    admin_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    action = db.Column(db.String(80), nullable=False)
    entity_type = db.Column(db.String(40), nullable=False)
    entity_id = db.Column(db.String(64), nullable=False)
    details = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "adminId": self.admin_id,
            "action": self.action,
            "entityType": self.entity_type,
            "entityId": self.entity_id,
            "details": self.details,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
