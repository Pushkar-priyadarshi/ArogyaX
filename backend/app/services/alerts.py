"""Notification and audit-log services."""

from ..extensions import db
from ..models import AuditLog, Notification, User
from ..utils.security import new_id


def notify(user_ids, ntype, title, message, link=""):
    if isinstance(user_ids, str):
        user_ids = [user_ids]
    for user_id in user_ids:
        if not user_id:
            continue
        db.session.add(
            Notification(
                id=new_id("not"),
                user_id=user_id,
                type=ntype,
                title=title,
                message=message,
                link=link,
            )
        )


def notify_once(user_ids, ntype, title, message, link="", dedupe_key=""):
    """Add a notification only when an equal one does not exist (dedupe by type, title, link and message)."""
    if isinstance(user_ids, str):
        user_ids = [user_ids]
    added = 0
    for user_id in user_ids:
        if not user_id:
            continue
        existing = db.session.execute(
            db.select(Notification.id)
            .where(Notification.user_id == user_id)
            .where(Notification.type == ntype)
            .where(Notification.title == title)
            .where(Notification.link == link)
            .where(Notification.message == message)
        ).scalar_one_or_none()
        if existing:
            continue
        db.session.add(
            Notification(
                id=new_id("not"),
                user_id=user_id,
                type=ntype,
                title=title,
                message=message,
                link=link,
            )
        )
        added += 1
    return added


def notify_admins(ntype, title, message, link=""):
    admins = db.session.execute(db.select(User.id).where(User.role == "ADMIN")).scalars().all()
    notify(list(admins), ntype, title, message, link)
    return len(admins)


def log_audit(admin_id, action, entity_type, entity_id, details=""):
    db.session.add(
        AuditLog(
            id=new_id("aud"),
            admin_id=admin_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
    )
