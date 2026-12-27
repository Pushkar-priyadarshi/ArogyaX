"""Initial hydration payload, health check, safe uploads, and static frontend."""

from pathlib import Path

from flask import Blueprint, current_app, jsonify, send_file, send_from_directory
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_, select, text
from werkzeug.utils import safe_join

from ..extensions import db
from ..models import (
    Category,
    Conversation,
    EquipmentRequest,
    Listing,
    Message,
    Notification,
    Review,
    SavedSearch,
    User,
    VerificationRequest,
    Wishlist,
)
from ..utils.security import optional_identity

bootstrap_bp = Blueprint("bootstrap", __name__, url_prefix="/api")

ALLOWED_FRONTEND_FILES = {
    "index.html",
    "login.html",
    "recipient.html",
    "seller.html",
    "admin.html",
    "technician.html",
    "verify.html",
    "equipment.js",
    "styles.css",
    "api.js",
    "store.js",
    "i18n.js",
    "app.js",
    "login.js",
    "mock-data.js",
    "ai-widget.js",
    "ai-features.js",
    "logo.svg",
    "favicon.svg",
    "favicon.ico",
    "manifest.json",
    "sw.js",
}


@bootstrap_bp.get("/health")
def health():
    """Readiness probe: checks database connectivity, upload dir, and AI subsystem status."""
    db_ok = False
    db_error = ""
    engine_name = db.engine.dialect.name
    try:
        db.session.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:  # noqa: BLE001
        db_error = str(exc)[:200]

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    uploads_ok = upload_dir.is_dir()

    from ..services.ai import listing_assistant, semantic_search

    _, gemini_err = listing_assistant.gemini_client()
    payload = {
        "status": "ok" if db_ok else "degraded",
        "database": {"ok": db_ok, "dialect": engine_name, "error": db_error},
        "uploadsReady": uploads_ok,
        "schedulerActive": "arogyax_scheduler" in current_app.extensions,
        "ai": {
            "geminiConfigured": not gemini_err,
            "embeddingModel": semantic_search.model_status().get("available", False),
        },
    }
    return jsonify(payload), (200 if db_ok else 503)


@bootstrap_bp.get("/bootstrap")
def bootstrap():
    from ..services.equipment.scoring import refresh_equipment_statuses

    try:
        refresh_equipment_statuses()
    except Exception:  # noqa: BLE001 - bootstrap must stay available
        db.session.rollback()
    data = {
        "categories": [
            c.to_client()
            for c in db.session.execute(
                select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
            ).scalars()
        ],
        "listings": [
            l.to_client()
            for l in db.session.execute(
                select(Listing).where(Listing.status == "ACTIVE").order_by(Listing.created_at.desc())
            ).scalars()
        ],
        "me": None,
    }

    identity = optional_identity()
    if identity:
        user = db.session.get(User, identity)
        if user and not user.is_suspended:
            data["me"] = user.to_client()
            data["requests"] = [
                r.to_client()
                for r in db.session.execute(
                    select(EquipmentRequest)
                    .where(or_(EquipmentRequest.recipient_id == user.id, EquipmentRequest.seller_id == user.id))
                    .order_by(EquipmentRequest.created_at.desc())
                ).scalars()
            ]
            data["myListings"] = [
                l.to_client()
                for l in db.session.execute(
                    select(Listing).where(Listing.seller_id == user.id).order_by(Listing.created_at.desc())
                ).scalars()
            ]
            data["wishlist"] = [
                w.to_client()
                for w in db.session.execute(select(Wishlist).where(Wishlist.user_id == user.id)).scalars()
            ]
            conversations = db.session.execute(
                select(Conversation)
                .where(or_(Conversation.participant_a == user.id, Conversation.participant_b == user.id))
                .order_by(Conversation.created_at.desc())
            ).scalars().all()
            data["conversations"] = [c.to_client() for c in conversations]
            if conversations:
                conv_ids = [c.id for c in conversations]
                data["messages"] = [
                    m.to_client()
                    for m in db.session.execute(
                        select(Message).where(Message.conversation_id.in_(conv_ids)).order_by(Message.created_at)
                    ).scalars()
                ]
            else:
                data["messages"] = []
            data["notifications"] = [
                n.to_client()
                for n in db.session.execute(
                    select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc())
                ).scalars()
            ]
            data["savedSearches"] = [
                s.to_client()
                for s in db.session.execute(
                    select(SavedSearch).where(SavedSearch.user_id == user.id).order_by(SavedSearch.created_at.desc())
                ).scalars()
            ]
            data["myReviews"] = [
                r.to_client()
                for r in db.session.execute(
                    select(Review).where(Review.reviewer_id == user.id).order_by(Review.created_at.desc())
                ).scalars()
            ]
            data["verificationRequests"] = [
                v.to_client()
                for v in db.session.execute(
                    select(VerificationRequest)
                    .where(VerificationRequest.user_id == user.id)
                    .order_by(VerificationRequest.created_at.desc())
                ).scalars()
            ]
    return jsonify(data)


@bootstrap_bp.put("/notifications/read-all")
@jwt_required()
def mark_all_notifications_read():
    identity = get_jwt_identity()
    rows = db.session.execute(
        select(Notification).where(Notification.user_id == identity).where(Notification.is_read.is_(False))
    ).scalars().all()
    for notification in rows:
        notification.is_read = True
    db.session.commit()
    return jsonify({"ok": True, "updated": len(rows)})


@bootstrap_bp.put("/notifications/<notification_id>/read")
@jwt_required()
def mark_notification_read(notification_id):
    identity = get_jwt_identity()
    notification = db.session.get(Notification, notification_id)
    if not notification or notification.user_id != identity:
        return jsonify({"error": "Notification not found."}), 404
    notification.is_read = True
    db.session.commit()
    return jsonify({"ok": True, "notification": notification.to_client()})


@bootstrap_bp.get("/uploads/<path:filename>")
def uploaded_file(filename):
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = safe_join(str(root), filename)
    if not target:
        return jsonify({"error": "Resource not found."}), 404
    path = Path(target).resolve()
    if path.parent != root and root / "listings" != path.parent and root / "verification" != path.parent and root / "avatars" != path.parent:
        return jsonify({"error": "Resource not found."}), 404
    if not path.is_file():
        return jsonify({"error": "Resource not found."}), 404
    return send_file(path, conditional=True)


def register_frontend_routes(app):
    """Serve whitelisted frontend assets from the project root for single-server mode."""

    @app.get("/")
    def _frontend_index():
        return send_from_directory(app.config["FRONTEND_DIR"], "index.html")

    @app.get("/<string:filename>")
    def _frontend_asset(filename):
        if filename not in ALLOWED_FRONTEND_FILES:
            return jsonify({"error": "Resource not found."}), 404
        return send_from_directory(app.config["FRONTEND_DIR"], filename)
