"""Community feature APIs: handover confirmation, reviews, verification docs and saved searches."""

import secrets
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import select

from ..extensions import db
from ..models import (
    EquipmentRequest,
    Handover,
    Listing,
    Review,
    SavedSearch,
    User,
    VerificationRequest,
    utcnow,
)
from ..services.ai import on_listing_deactivated, on_request_completed
from ..services.alerts import notify, notify_admins
from ..utils.security import new_id, require_active_user

features_bp = Blueprint("features", __name__, url_prefix="/api")

VERIFICATION_DOC_TYPES = ("NGO_CERTIFICATE", "GST_CERTIFICATE", "CLINIC_LICENSE", "ID_PROOF", "OTHER")
DOC_SIGNATURES = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"RIFF", ".webp"),
    (b"%PDF", ".pdf"),
)


# ---- Handover (pickup confirmation) ----
def _find_request_for(request_id, user):
    req = db.session.get(EquipmentRequest, request_id)
    if not req:
        return None, (jsonify({"error": "Request not found."}), 404)
    if user.id not in (req.recipient_id, req.seller_id):
        return None, (jsonify({"error": "Only exchange participants can manage this handover."}), 403)
    return req, None


@features_bp.post("/requests/<request_id>/handover")
@jwt_required()
def start_handover(request_id):
    user, err = require_active_user()
    if err:
        return err
    req, error = _find_request_for(request_id, user)
    if error:
        return error
    if req.status != "ACCEPTED":
        return jsonify({"error": "Start the handover only after the request is ACCEPTED."}), 409

    from ..services.equipment.scoring import equipment_exchange_error, equipment_for_listing

    block_error = equipment_exchange_error(equipment_for_listing(req.listing_id))
    if block_error:
        return jsonify({"error": block_error}), 409
    if req.handover:
        return jsonify({"handover": req.handover.to_client(), "request": req.to_client()}), 200
    handover = Handover(
        id=new_id("hnd"),
        request_id=req.id,
        code=f"{secrets.randbelow(900000) + 100000}",
        status="PENDING",
    )
    db.session.add(handover)
    other = req.recipient_id if user.id == req.seller_id else req.seller_id
    listing = db.session.get(Listing, req.listing_id)
    notify(
        other,
        "HANDOVER_STARTED",
        "Handover Code Ready",
        f'{user.full_name} started the handover for "{listing.title if listing else "equipment"}". Open Requests to see the pickup code.',
        "requests",
    )
    db.session.commit()
    return jsonify({"handover": handover.to_client(), "request": req.to_client()}), 201


@features_bp.post("/handovers/<handover_id>/confirm")
@jwt_required()
def confirm_handover(handover_id):
    user, err = require_active_user()
    if err:
        return err
    handover = db.session.get(Handover, handover_id)
    if not handover:
        return jsonify({"error": "Handover not found."}), 404
    req = db.session.get(EquipmentRequest, handover.request_id)
    if not req or user.id not in (req.recipient_id, req.seller_id):
        return jsonify({"error": "Only exchange participants can confirm this handover."}), 403
    if handover.status != "PENDING":
        return jsonify({"error": "This handover is already closed."}), 409

    from ..services.equipment.scoring import equipment_exchange_error, equipment_for_listing

    block_error = equipment_exchange_error(equipment_for_listing(req.listing_id))
    if block_error:
        return jsonify({"error": block_error}), 409
    code = str((request.get_json(silent=True) or {}).get("code") or "").strip()
    if code != handover.code:
        return jsonify({"error": "Wrong handover code. Please check the code and try again."}), 400

    is_recipient = user.id == req.recipient_id
    if is_recipient and handover.recipient_confirmed_at:
        return jsonify({"error": "You already confirmed this handover."}), 409
    if not is_recipient and handover.seller_confirmed_at:
        return jsonify({"error": "You already confirmed this handover."}), 409
    if is_recipient:
        handover.recipient_confirmed_at = utcnow()
    else:
        handover.seller_confirmed_at = utcnow()

    listing = db.session.get(Listing, req.listing_id)
    title = listing.title if listing else "equipment"
    other = req.seller_id if is_recipient else req.recipient_id
    if handover.recipient_confirmed_at and handover.seller_confirmed_at:
        handover.status = "COMPLETED"
        handover.completed_at = utcnow()
        req.status = "COMPLETED"
        if listing and listing.status in ("ACTIVE", "UNAVAILABLE"):
            listing.status = "COMPLETED"
        notify(
            [req.recipient_id, req.seller_id],
            "HANDOVER_COMPLETED",
            "Handover Completed",
            f'Both sides confirmed the handover for "{title}". Please leave a review.',
            "requests",
        )
        db.session.commit()
        if listing:
            on_listing_deactivated(listing.id)
        on_request_completed(req.recipient_id, req.listing_id)
    else:
        notify(
            other,
            "HANDOVER_PARTIAL",
            "Handover Confirmed by Other Side",
            f'{user.full_name} confirmed the handover for "{title}". Confirm with the same code to complete it.',
            "requests",
        )
        db.session.commit()
    return jsonify({"handover": handover.to_client(), "request": req.to_client()})


@features_bp.put("/handovers/<handover_id>/cancel")
@jwt_required()
def cancel_handover(handover_id):
    user, err = require_active_user()
    if err:
        return err
    handover = db.session.get(Handover, handover_id)
    if not handover:
        return jsonify({"error": "Handover not found."}), 404
    req = db.session.get(EquipmentRequest, handover.request_id)
    if not req or user.id not in (req.recipient_id, req.seller_id):
        return jsonify({"error": "Only exchange participants can cancel this handover."}), 403
    if handover.status != "PENDING":
        return jsonify({"error": "Only a pending handover can be cancelled."}), 409
    other = req.seller_id if user.id == req.recipient_id else req.recipient_id
    listing = db.session.get(Listing, req.listing_id)
    title = listing.title if listing else "equipment"
    db.session.delete(handover)
    notify(
        other,
        "HANDOVER_CANCELLED",
        "Handover Cancelled",
        f'{user.full_name} cancelled the handover for "{title}". You can start a new one from Requests.',
        "requests",
    )
    db.session.commit()
    return jsonify({"ok": True, "request": req.to_client()})


# ---- Reviews ----
@features_bp.post("/requests/<request_id>/reviews")
@jwt_required()
def create_review(request_id):
    user, err = require_active_user()
    if err:
        return err
    req = db.session.get(EquipmentRequest, request_id)
    if not req:
        return jsonify({"error": "Request not found."}), 404
    if user.id not in (req.recipient_id, req.seller_id):
        return jsonify({"error": "Only exchange participants can leave a review."}), 403
    if req.status != "COMPLETED":
        return jsonify({"error": "Reviews open after the handover is completed."}), 409
    data = request.get_json(silent=True) or {}
    try:
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        return jsonify({"error": "Rating must be a whole number from 1 to 5."}), 400
    if rating < 1 or rating > 5:
        return jsonify({"error": "Rating must be from 1 to 5."}), 400
    comment = (data.get("comment") or "").strip()[:500]
    existing = db.session.execute(
        select(Review).where(Review.request_id == req.id, Review.reviewer_id == user.id)
    ).scalar_one_or_none()
    if existing:
        return jsonify({"error": "You already reviewed this exchange."}), 409
    reviewee_id = req.seller_id if user.id == req.recipient_id else req.recipient_id
    review = Review(
        id=new_id("rev"),
        request_id=req.id,
        reviewer_id=user.id,
        reviewee_id=reviewee_id,
        rating=rating,
        comment=comment,
    )
    db.session.add(review)
    listing = db.session.get(Listing, req.listing_id)
    notify(
        reviewee_id,
        "NEW_REVIEW",
        "New Review Received",
        f'{user.full_name} rated the exchange for "{listing.title if listing else "equipment"}" {rating}/5.',
        "requests",
    )
    db.session.commit()
    return jsonify({"review": review.to_client()}), 201


@features_bp.get("/users/<user_id>/reviews")
def user_reviews(user_id):
    rows = db.session.execute(
        select(Review).where(Review.reviewee_id == user_id).order_by(Review.created_at.desc()).limit(50)
    ).scalars().all()
    return jsonify({"items": [r.to_client() for r in rows]})


# ---- Seller / NGO verification ----
def _sniff_doc(header):
    for signature, ext in DOC_SIGNATURES:
        if header.startswith(signature):
            if ext == ".webp" and header[8:12] != b"WEBP":
                return None
            return ext
    return None


@features_bp.post("/verification")
@jwt_required()
def submit_verification():
    user, err = require_active_user()
    if err:
        return err
    if user.is_verified:
        return jsonify({"error": "Your account is already verified."}), 409
    pending = db.session.execute(
        select(VerificationRequest.id)
        .where(VerificationRequest.user_id == user.id)
        .where(VerificationRequest.status == "PENDING")
    ).scalar_one_or_none()
    if pending:
        return jsonify({"error": "You already have a verification request waiting for review."}), 409

    doc_type = (request.form.get("docType") or "OTHER").strip().upper()
    if doc_type not in VERIFICATION_DOC_TYPES:
        return jsonify({"error": "Unknown document type."}), 400
    note = (request.form.get("note") or "").strip()[:500]
    storage = request.files.get("document")
    if not storage or not storage.filename:
        return jsonify({"error": "Please attach a document (JPEG, PNG, WebP or PDF)."}), 400
    storage.stream.seek(0)
    header = storage.stream.read(16)
    storage.stream.seek(0)
    ext = _sniff_doc(header)
    if not ext:
        return jsonify({"error": "Only JPEG, PNG, WebP images or PDF documents are allowed."}), 400
    storage.stream.seek(0, 2)
    size = storage.stream.tell()
    storage.stream.seek(0)
    if size <= 0 or size > current_app.config["MAX_IMAGE_BYTES"]:
        return jsonify({"error": "Document must be 5 MB or smaller."}), 400

    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "verification"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(12)}{ext}"
    storage.save(target_dir / safe_name)

    record = VerificationRequest(
        id=new_id("ver"),
        user_id=user.id,
        doc_type=doc_type,
        doc_path=f"verification/{safe_name}",
        note=note,
        status="PENDING",
    )
    db.session.add(record)
    notify_admins(
        "VERIFICATION_QUEUE",
        "New Verification Request",
        f'{user.full_name} uploaded a {doc_type.replace("_", " ").title()} document for review.',
        "verifications",
    )
    db.session.commit()
    return jsonify({"verification": record.to_client()}), 201


@features_bp.get("/verification/mine")
@jwt_required()
def my_verifications():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(VerificationRequest)
        .where(VerificationRequest.user_id == user.id)
        .order_by(VerificationRequest.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [v.to_client() for v in rows]})


# ---- Saved searches ----
@features_bp.get("/saved-searches")
@jwt_required()
def list_saved_searches():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(SavedSearch).where(SavedSearch.user_id == user.id).order_by(SavedSearch.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [s.to_client() for s in rows]})


@features_bp.post("/saved-searches")
@jwt_required()
def create_saved_search():
    import json

    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    filters = data.get("filters")
    if not isinstance(filters, dict):
        return jsonify({"error": "Filters are required."}), 400
    allowed = ("q", "categoryId", "state", "city", "pricing", "minPrice", "maxPrice", "condition", "verifiedOnly")
    clean = {k: filters.get(k) for k in allowed if filters.get(k) not in (None, "")}
    if not clean:
        return jsonify({"error": "Set at least one filter before saving the search."}), 400
    name = (data.get("name") or "").strip()[:120] or "My saved search"
    count = db.session.execute(
        select(SavedSearch.id).where(SavedSearch.user_id == user.id)
    ).scalars().all()
    if len(count) >= 20:
        return jsonify({"error": "You can save up to 20 searches."}), 409
    record = SavedSearch(
        id=new_id("sav"),
        user_id=user.id,
        name=name,
        filters_json=json.dumps(clean),
        alerts_enabled=True,
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({"savedSearch": record.to_client()}), 201


@features_bp.delete("/saved-searches/<search_id>")
@jwt_required()
def delete_saved_search(search_id):
    user, err = require_active_user()
    if err:
        return err
    record = db.session.get(SavedSearch, search_id)
    if not record or record.user_id != user.id:
        return jsonify({"error": "Saved search not found."}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})
