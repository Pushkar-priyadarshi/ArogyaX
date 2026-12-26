"""Administrator console APIs. Every route requires the ADMIN role."""

from functools import wraps

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_, select

from ..extensions import db
from ..models import (
    AuditLog,
    Category,
    EquipmentRequest,
    Listing,
    Review,
    SafetyReport,
    User,
    VerificationRequest,
    utcnow,
)
from ..services.ai import on_listing_activated, on_listing_deactivated
from ..services.alerts import log_audit, notify
from ..utils.security import new_id
from ..utils.validation import detect_prohibited_medicine
from .listings import current_user

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user.role != "ADMIN":
            return jsonify({"error": "Administrator authorisation required."}), 403
        return fn(*args, **kwargs)

    return wrapper


@admin_bp.get("/dashboard")
@admin_required
def dashboard():
    users_total = db.session.execute(select(func.count(User.id))).scalar() or 0
    verified = db.session.execute(select(func.count(User.id)).where(User.is_verified.is_(True))).scalar() or 0
    active = db.session.execute(select(func.count(Listing.id)).where(Listing.status == "ACTIVE")).scalar() or 0
    pending = db.session.execute(select(func.count(Listing.id)).where(Listing.status == "PENDING")).scalar() or 0
    rejected = db.session.execute(select(func.count(Listing.id)).where(Listing.status == "REJECTED")).scalar() or 0
    open_reports = db.session.execute(select(func.count(SafetyReport.id)).where(SafetyReport.status == "OPEN")).scalar() or 0
    completed = db.session.execute(select(func.count(EquipmentRequest.id)).where(EquipmentRequest.status == "COMPLETED")).scalar() or 0

    distribution = db.session.execute(
        select(Category.id, Category.name, func.count(Listing.id))
        .outerjoin(Listing, (Listing.category_id == Category.id) & (Listing.status == "ACTIVE"))
        .group_by(Category.id, Category.name)
        .order_by(Category.name)
    ).all()

    recent = db.session.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(12)).scalars().all()

    return jsonify(
        {
            "users": users_total,
            "verifiedUsers": verified,
            "activeListings": active,
            "pendingListings": pending,
            "rejectedListings": rejected,
            "openReports": open_reports,
            "completedExchanges": completed,
            "distribution": [{"categoryId": r[0], "name": r[1], "count": r[2] or 0} for r in distribution],
            "recentActivity": [a.to_client() for a in recent],
        }
    )


@admin_bp.get("/listings/pending")
@admin_required
def pending_listings():
    rows = db.session.execute(
        select(Listing).where(Listing.status == "PENDING").order_by(Listing.created_at)
    ).scalars().all()
    return jsonify({"items": [l.to_client() for l in rows]})


@admin_bp.get("/listings")
@admin_required
def all_listings():
    rows = db.session.execute(select(Listing).order_by(Listing.created_at.desc())).scalars().all()
    return jsonify({"items": [l.to_client() for l in rows]})


def _apply_approve(admin, listing):
    listing.status = "ACTIVE"
    listing.rejection_reason = ""
    notify(
        listing.seller_id,
        "LISTING_APPROVED",
        "Listing Approved & Live",
        f'Your listing "{listing.title}" passed moderation and is now publicly visible.',
        "listings",
    )
    log_audit(admin.id, "LISTING_APPROVE", "listing", listing.id, listing.title)


def _apply_reject(admin, listing, reason):
    was_active = listing.status == "ACTIVE"
    listing.status = "REJECTED"
    listing.rejection_reason = reason
    notify(
        listing.seller_id,
        "LISTING_REJECTED",
        "Listing Rejected",
        f'Your listing "{listing.title}" was rejected: {reason}',
        "listings",
    )
    log_audit(admin.id, "LISTING_REJECT", "listing", listing.id, reason)
    return was_active


@admin_bp.put("/listings/<listing_id>/approve")
@admin_required
def approve(listing_id):
    admin = current_user()
    listing = db.session.get(Listing, listing_id)
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    _apply_approve(admin, listing)
    db.session.commit()
    on_listing_activated(listing.id)
    return jsonify({"listing": listing.to_client()})


@admin_bp.put("/listings/<listing_id>/reject")
@admin_required
def reject(listing_id):
    admin = current_user()
    listing = db.session.get(Listing, listing_id)
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    reason = ((request.get_json(silent=True) or {}).get("reason") or "").strip()
    if not reason:
        return jsonify({"error": "Please provide a clear rejection reason for the donor."}), 400
    was_active = _apply_reject(admin, listing, reason)
    db.session.commit()
    if was_active:
        on_listing_deactivated(listing.id)
    return jsonify({"listing": listing.to_client()})


@admin_bp.post("/listings/bulk")
@admin_required
def bulk_listings():
    """Approve or reject up to 100 listings in one action."""
    admin = current_user()
    data = request.get_json(silent=True) or {}
    ids = data.get("ids")
    action = str(data.get("action") or "").strip().upper()
    if not isinstance(ids, list) or not ids:
        return jsonify({"error": "Select at least one listing."}), 400
    if len(ids) > 100:
        return jsonify({"error": "You can act on up to 100 listings at once."}), 400
    if action not in ("APPROVE", "REJECT"):
        return jsonify({"error": "Bulk action must be APPROVE or REJECT."}), 400
    reason = (data.get("reason") or "").strip()
    if action == "REJECT" and not reason:
        return jsonify({"error": "Please provide a clear rejection reason for the donors."}), 400

    updated = []
    deactivated_ids = []
    skipped = 0
    for listing_id in ids:
        listing = db.session.get(Listing, str(listing_id))
        if not listing:
            skipped += 1
            continue
        if action == "APPROVE":
            _apply_approve(admin, listing)
        else:
            if _apply_reject(admin, listing, reason):
                deactivated_ids.append(listing.id)
        updated.append(listing)
    db.session.commit()
    for listing in updated:
        if listing.status == "ACTIVE":
            on_listing_activated(listing.id)
    for listing_id in deactivated_ids:
        on_listing_deactivated(listing_id)
    return jsonify({"items": [l.to_client() for l in updated], "updated": len(updated), "skipped": skipped})


@admin_bp.get("/users")
@admin_required
def users():
    args = request.args
    query = select(User)
    q = (args.get("q") or "").strip()
    if q:
        like = f"%{q.lower()}%"
        query = query.where(or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like), func.lower(User.user_id).like(like)))
    if args.get("type"):
        query = query.where(User.account_type == args["type"])
    rows = db.session.execute(query.order_by(User.created_at.desc())).scalars().all()
    return jsonify({"items": [u.to_client() for u in rows]})


@admin_bp.put("/users/<user_id>/verify")
@admin_required
def verify_user(user_id):
    admin = current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    user.is_verified = not user.is_verified
    log_audit(admin.id, "USER_VERIFY_TOGGLE", "user", user.id, f"verified={user.is_verified}")
    db.session.commit()
    return jsonify({"user": user.to_client()})


@admin_bp.put("/users/<user_id>/suspend")
@admin_required
def suspend_user(user_id):
    admin = current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    if user.role == "ADMIN":
        return jsonify({"error": "Cannot suspend administrator account."}), 409
    user.is_suspended = True
    log_audit(admin.id, "USER_SUSPEND", "user", user.id, user.user_id)
    db.session.commit()
    return jsonify({"user": user.to_client()})


@admin_bp.put("/users/<user_id>/reactivate")
@admin_required
def reactivate_user(user_id):
    admin = current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    user.is_suspended = False
    log_audit(admin.id, "USER_REACTIVATE", "user", user.id, user.user_id)
    db.session.commit()
    return jsonify({"user": user.to_client()})


@admin_bp.get("/categories")
@admin_required
def categories():
    rows = db.session.execute(select(Category).order_by(Category.name)).scalars().all()
    return jsonify({"items": [c.to_client() for c in rows]})


@admin_bp.post("/categories")
@admin_required
def create_category():
    return _save_category(None)


@admin_bp.put("/categories/<category_id>")
@admin_required
def update_category(category_id):
    return _save_category(category_id)


def _save_category(edit_id):
    admin = current_user()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Category name is required."}), 400
    if detect_prohibited_medicine(name):
        return jsonify({"error": "Medicines and consumables categories are disallowed under platform scope."}), 400
    slug = (data.get("slug") or name.lower().replace(" ", "-"))[:140]

    if edit_id:
        category = db.session.get(Category, edit_id)
        if not category:
            return jsonify({"error": "Category not found."}), 404
        category.name = name
        category.slug = slug
        category.description = (data.get("description") or "").strip()
        category.icon = data.get("icon") or category.icon
        log_audit(admin.id, "CATEGORY_UPDATE", "category", category.id, name)
    else:
        category = Category(
            id=new_id("cat"),
            name=name,
            slug=slug,
            description=(data.get("description") or "").strip(),
            icon=data.get("icon") or "other",
        )
        db.session.add(category)
        log_audit(admin.id, "CATEGORY_CREATE", "category", category.id, name)
    db.session.commit()
    return jsonify({"category": category.to_client()})


@admin_bp.delete("/categories/<category_id>")
@admin_required
def delete_category(category_id):
    admin = current_user()
    in_use = db.session.execute(select(Listing.id).where(Listing.category_id == category_id)).scalar_one_or_none()
    if in_use:
        return jsonify({"error": "Cannot delete a category that still has listings assigned."}), 409
    category = db.session.get(Category, category_id)
    if not category:
        return jsonify({"error": "Category not found."}), 404
    db.session.delete(category)
    log_audit(admin.id, "CATEGORY_DELETE", "category", category_id, category.name)
    db.session.commit()
    return jsonify({"ok": True})


@admin_bp.get("/reports")
@admin_required
def reports():
    rows = db.session.execute(select(SafetyReport).order_by(SafetyReport.created_at.desc())).scalars().all()
    return jsonify({"items": [r.to_client() for r in rows]})


@admin_bp.put("/reports/<report_id>/resolve")
@admin_required
def resolve_report(report_id):
    admin = current_user()
    report = db.session.get(SafetyReport, report_id)
    if not report:
        return jsonify({"error": "Report not found."}), 404
    data = request.get_json(silent=True) or {}
    action = (data.get("actionTaken") or "").strip()
    if not action:
        return jsonify({"error": "Please log the action taken."}), 400

    report.status = "RESOLVED"
    report.admin_notes = action
    report.resolved_at = utcnow()
    rejected_listing_id = None
    if data.get("alsoRejectListing"):
        listing = db.session.get(Listing, report.listing_id)
        if listing:
            if listing.status == "ACTIVE":
                rejected_listing_id = listing.id
            listing.status = "REJECTED"
            listing.rejection_reason = f"Removed following safety report: {action}"
            notify(
                listing.seller_id,
                "LISTING_REJECTED",
                "Listing Removed After Safety Review",
                listing.rejection_reason,
                "listings",
            )
    notify(
        report.reporter_id,
        "REPORT_RESOLVED",
        "Safety Report Resolved",
        f"Thank you — your report on listing was reviewed. Action: {action}",
        "browse",
    )
    log_audit(admin.id, "REPORT_RESOLVE", "report", report.id, action)
    db.session.commit()
    if rejected_listing_id:
        on_listing_deactivated(rejected_listing_id)
    return jsonify({"report": report.to_client()})


@admin_bp.get("/analytics")
@admin_required
def analytics():
    from collections import Counter

    from ..models import EquipmentRequest as RequestModel

    def month_series(datetimes):
        counts = Counter(dt.strftime("%Y-%m") for dt in datetimes if dt)
        now = utcnow()
        year, month = now.year, now.month
        labels = []
        for _ in range(6):
            labels.append(f"{year:04d}-{month:02d}")
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        labels.reverse()
        return [{"month": label, "count": counts.get(label, 0)} for label in labels]

    distribution = db.session.execute(
        select(Category.name, func.count(Listing.id))
        .outerjoin(Listing, (Listing.category_id == Category.id) & (Listing.status == "ACTIVE"))
        .group_by(Category.id, Category.name)
        .order_by(func.count(Listing.id).desc())
    ).all()
    by_state = db.session.execute(
        select(Listing.state, func.count(Listing.id))
        .where(Listing.status == "ACTIVE")
        .group_by(Listing.state)
        .order_by(func.count(Listing.id).desc())
        .limit(10)
    ).all()
    request_status = db.session.execute(
        select(RequestModel.status, func.count(RequestModel.id)).group_by(RequestModel.status)
    ).all()
    listing_dates = db.session.execute(select(Listing.created_at)).scalars().all()
    user_dates = db.session.execute(select(User.created_at)).scalars().all()
    top_viewed = db.session.execute(
        select(Listing).where(Listing.status == "ACTIVE").order_by(Listing.views.desc()).limit(5)
    ).scalars().all()
    review_row = db.session.execute(select(func.avg(Review.rating), func.count(Review.id))).one()
    pending_verifications = db.session.execute(
        select(func.count(VerificationRequest.id)).where(VerificationRequest.status == "PENDING")
    ).scalar() or 0

    return jsonify(
        {
            "listingsByCategory": [{"name": row[0], "count": row[1] or 0} for row in distribution],
            "listingsByState": [{"name": row[0], "count": row[1] or 0} for row in by_state],
            "requestsByStatus": {row[0]: row[1] or 0 for row in request_status},
            "listingsByMonth": month_series(listing_dates),
            "usersByMonth": month_series(user_dates),
            "topViewed": [
                {"id": l.id, "title": l.title, "city": l.city, "views": l.views} for l in top_viewed
            ],
            "reviews": {
                "average": round(float(review_row[0]), 2) if review_row[0] is not None else 0.0,
                "count": int(review_row[1] or 0),
            },
            "pendingVerifications": pending_verifications,
        }
    )


@admin_bp.get("/verifications")
@admin_required
def verification_requests():
    status = (request.args.get("status") or "").strip().upper()
    stmt = select(VerificationRequest)
    if status in ("PENDING", "APPROVED", "REJECTED"):
        stmt = stmt.where(VerificationRequest.status == status)
    rows = db.session.execute(stmt.order_by(VerificationRequest.created_at.desc())).scalars().all()
    return jsonify({"items": [v.to_client(include_user=True) for v in rows]})


@admin_bp.put("/verifications/<verification_id>/approve")
@admin_required
def approve_verification(verification_id):
    admin = current_user()
    record = db.session.get(VerificationRequest, verification_id)
    if not record:
        return jsonify({"error": "Verification request not found."}), 404
    if record.status != "PENDING":
        return jsonify({"error": "This verification request is already closed."}), 409
    user = db.session.get(User, record.user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    record.status = "APPROVED"
    record.reviewed_by = admin.id
    record.reviewed_at = utcnow()
    record.admin_notes = ""
    user.is_verified = True
    notify(
        user.id,
        "VERIFICATION_APPROVED",
        "Account Verified",
        "Your verification document was approved. Your Verified badge is now visible on your listings.",
        "listings",
    )
    log_audit(admin.id, "VERIFICATION_APPROVE", "verification", record.id, user.user_id)
    db.session.commit()
    return jsonify({"verification": record.to_client(include_user=True), "user": user.to_client()})


@admin_bp.put("/verifications/<verification_id>/reject")
@admin_required
def reject_verification(verification_id):
    admin = current_user()
    record = db.session.get(VerificationRequest, verification_id)
    if not record:
        return jsonify({"error": "Verification request not found."}), 404
    if record.status != "PENDING":
        return jsonify({"error": "This verification request is already closed."}), 409
    reason = ((request.get_json(silent=True) or {}).get("reason") or "").strip()
    if not reason:
        return jsonify({"error": "Please give a reason so the user can fix the document."}), 400
    record.status = "REJECTED"
    record.admin_notes = reason
    record.reviewed_by = admin.id
    record.reviewed_at = utcnow()
    notify(
        record.user_id,
        "VERIFICATION_REJECTED",
        "Verification Not Approved",
        f"Your verification document was not approved: {reason}",
        "verification",
    )
    log_audit(admin.id, "VERIFICATION_REJECT", "verification", record.id, reason)
    db.session.commit()
    return jsonify({"verification": record.to_client(include_user=True)})


@admin_bp.get("/audit-logs")
@admin_required
def audit_logs():
    args = request.args
    stmt = select(AuditLog)
    if args.get("action"):
        stmt = stmt.where(AuditLog.action == args["action"].strip())
    if args.get("entityType"):
        stmt = stmt.where(AuditLog.entity_type == args["entityType"].strip())
    try:
        limit = max(1, min(int(args.get("limit") or 50), 200))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid integer value for limit."}), 400
    rows = db.session.execute(stmt.order_by(AuditLog.created_at.desc()).limit(limit)).scalars().all()
    return jsonify({"items": [a.to_client() for a in rows]})
