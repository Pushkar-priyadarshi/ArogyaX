"""Safety / regulatory reporting."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import select

from ..extensions import db
from ..models import Listing, SafetyReport, User
from ..services.alerts import notify_admins
from ..utils.security import new_id, require_active_user

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.post("")
@jwt_required()
def create_report():
    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    listing = db.session.get(Listing, data.get("listingId") or "")
    reason = (data.get("reason") or "").strip()
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    if not reason:
        return jsonify({"error": "A report reason is required."}), 400

    reported_user_id = listing.seller_id
    requested_user_id = (data.get("reportedUserId") or "").strip()
    if requested_user_id:
        if requested_user_id == user.id:
            return jsonify({"error": "You cannot report your own account."}), 409
        if not db.session.get(User, requested_user_id):
            return jsonify({"error": "Reported user not found."}), 404
        reported_user_id = requested_user_id
    else:
        if reported_user_id == user.id:
            return jsonify({"error": "You cannot report your own listing."}), 409

    report = SafetyReport(
        id=new_id("rep"),
        reporter_id=user.id,
        reported_user_id=reported_user_id,
        listing_id=listing.id,
        reason=reason,
        description=(data.get("description") or "").strip(),
        status="OPEN",
    )
    db.session.add(report)
    notify_admins(
        "NEW_REPORT",
        "New Safety / Regulatory Report",
        f'Listing "{listing.title}" reported for {reason}.',
        "reports",
    )
    db.session.commit()
    return jsonify({"report": report.to_client()}), 201


@reports_bp.get("/mine")
@jwt_required()
def my_reports():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(SafetyReport).where(SafetyReport.reporter_id == user.id).order_by(SafetyReport.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [r.to_client() for r in rows]})
