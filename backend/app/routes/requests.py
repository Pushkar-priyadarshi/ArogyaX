"""Equipment request lifecycle with server-enforced transitions."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_, select

from ..extensions import db
from ..models import Conversation, EquipmentRequest, Listing, User
from ..models.exchange import REQUEST_TRANSITIONS
from ..services.ai import on_request_completed, on_request_created
from ..services.alerts import notify
from ..utils.security import new_code, new_id, require_active_user

requests_bp = Blueprint("requests", __name__, url_prefix="/api/requests")


def _ensure_conversation(listing_id, user_a, user_b):
    pair = (min(user_a, user_b), max(user_a, user_b))
    existing = db.session.execute(
        select(Conversation)
        .where(Conversation.listing_id == listing_id)
        .where(
            or_(
                (Conversation.participant_a == pair[0]) & (Conversation.participant_b == pair[1]),
                (Conversation.participant_a == pair[1]) & (Conversation.participant_b == pair[0]),
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    conversation = Conversation(
        id=new_id("conv"), listing_id=listing_id, participant_a=pair[0], participant_b=pair[1]
    )
    db.session.add(conversation)
    return conversation


@requests_bp.post("")
@jwt_required()
def create_request():
    user, err = require_active_user()
    if err:
        return err

    data = request.get_json(silent=True) or {}
    listing = db.session.get(Listing, data.get("listingId") or "")
    if not listing or listing.status != "ACTIVE":
        return jsonify({"error": "Requests are allowed only on ACTIVE approved listings."}), 404
    if listing.seller_id == user.id:
        return jsonify({"error": "You cannot submit a request on your own listing."}), 409

    from ..services.equipment.scoring import equipment_exchange_error, equipment_for_listing

    block_error = equipment_exchange_error(equipment_for_listing(listing.id))
    if block_error:
        return jsonify({"error": block_error}), 409

    active = db.session.execute(
        select(EquipmentRequest.id)
        .where(EquipmentRequest.listing_id == listing.id)
        .where(EquipmentRequest.recipient_id == user.id)
        .where(EquipmentRequest.status.in_(("PENDING", "ACCEPTED")))
    ).scalar_one_or_none()
    if active:
        return jsonify({"error": "You already have an active request for this listing."}), 409

    req = EquipmentRequest(
        id=new_id("req"),
        request_code=new_code("REQ"),
        listing_id=listing.id,
        recipient_id=user.id,
        seller_id=listing.seller_id,
        message=(data.get("message") or "").strip() or "Interested in this medical equipment.",
        status="PENDING",
    )
    db.session.add(req)
    notify(
        listing.seller_id,
        "NEW_REQUEST",
        "New Equipment Request",
        f'{user.full_name} requested "{listing.title}".',
        "requests",
    )
    db.session.commit()
    on_request_created(user.id, listing.id)
    return jsonify({"request": req.to_client()}), 201


@requests_bp.get("/received")
@jwt_required()
def received():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(EquipmentRequest)
        .where(EquipmentRequest.seller_id == user.id)
        .order_by(EquipmentRequest.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [r.to_client() for r in rows]})


@requests_bp.get("/sent")
@jwt_required()
def sent():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(EquipmentRequest)
        .where(EquipmentRequest.recipient_id == user.id)
        .order_by(EquipmentRequest.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [r.to_client() for r in rows]})


def _transition(request_id, actor, next_status):
    req = db.session.get(EquipmentRequest, request_id)
    if not req:
        return jsonify({"error": "Request not found."}), 404
    if next_status not in REQUEST_TRANSITIONS.get(req.status, set()):
        return jsonify({"error": f"Invalid request transition from {req.status} to {next_status}."}), 409

    listing = db.session.get(Listing, req.listing_id)
    title = listing.title if listing else "equipment"

    if next_status in ("ACCEPTED", "REJECTED"):
        if req.seller_id != actor.id:
            return jsonify({"error": "Only the listing owner can accept or reject requests."}), 403
        req.status = next_status
        if next_status == "ACCEPTED":
            _ensure_conversation(req.listing_id, req.recipient_id, req.seller_id)
        notify(
            req.recipient_id,
            f"REQUEST_{next_status}",
            "Request Accepted" if next_status == "ACCEPTED" else "Request Declined",
            f'{actor.full_name} {next_status.lower()} your request for "{title}".',
            "requests",
        )
    elif next_status == "CANCELLED":
        if req.recipient_id != actor.id:
            return jsonify({"error": "Only the requester can cancel this request."}), 403
        req.status = "CANCELLED"
        notify(
            req.seller_id,
            "REQUEST_CANCELLED",
            "Request Cancelled",
            f'{actor.full_name} cancelled their request for "{title}".',
            "requests",
        )
    elif next_status == "COMPLETED":
        if req.recipient_id != actor.id and req.seller_id != actor.id:
            return jsonify({"error": "Only exchange participants can mark a handover completed."}), 403
        req.status = "COMPLETED"
        other = req.recipient_id if actor.id == req.seller_id else req.seller_id
        notify(
            other,
            "REQUEST_COMPLETED",
            "Exchange Marked Completed",
            f'Handover for "{title}" was marked COMPLETED.',
            "requests",
        )
    db.session.commit()
    if next_status == "COMPLETED":
        on_request_completed(req.recipient_id, req.listing_id)
    return jsonify({"request": req.to_client()})


@requests_bp.put("/<request_id>/accept")
@jwt_required()
def accept(request_id):
    user, err = require_active_user()
    if err:
        return err
    return _transition(request_id, user, "ACCEPTED")


@requests_bp.put("/<request_id>/reject")
@jwt_required()
def reject(request_id):
    user, err = require_active_user()
    if err:
        return err
    return _transition(request_id, user, "REJECTED")


@requests_bp.put("/<request_id>/cancel")
@jwt_required()
def cancel(request_id):
    user, err = require_active_user()
    if err:
        return err
    return _transition(request_id, user, "CANCELLED")


@requests_bp.put("/<request_id>/complete")
@jwt_required()
def complete(request_id):
    user, err = require_active_user()
    if err:
        return err
    return _transition(request_id, user, "COMPLETED")
