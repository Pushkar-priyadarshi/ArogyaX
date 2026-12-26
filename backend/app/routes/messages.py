"""Participant-only messaging APIs."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_, select

from ..extensions import db
from ..models import Conversation, EquipmentRequest, Listing, Message, User
from ..services.ai import on_message_created
from ..services.alerts import notify
from ..utils.security import new_id, require_active_user
from .requests import _ensure_conversation

messages_bp = Blueprint("messages", __name__, url_prefix="/api/messages")


def _load_conversation(conversation_id, user):
    conversation = db.session.get(Conversation, conversation_id)
    if not conversation:
        return None, (jsonify({"error": "Conversation not found."}), 404)
    if conversation.participant_a != user.id and conversation.participant_b != user.id:
        return None, (jsonify({"error": "Access denied: participant-only conversation."}), 403)
    return conversation, None


@messages_bp.get("/conversations")
@jwt_required()
def conversations():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(Conversation)
        .where(or_(Conversation.participant_a == user.id, Conversation.participant_b == user.id))
        .order_by(Conversation.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [c.to_client() for c in rows]})


@messages_bp.post("/ensure")
@jwt_required()
def ensure_conversation():
    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    listing = db.session.get(Listing, data.get("listingId") or "")
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    if user.id == listing.seller_id:
        other_id = data.get("otherUserId") or ""
        if not other_id or other_id == user.id:
            return jsonify({"error": "Specify a valid participant."}), 400
        if not db.session.get(User, other_id):
            return jsonify({"error": "User not found."}), 404
    else:
        has_request = db.session.execute(
            select(EquipmentRequest.id)
            .where(EquipmentRequest.listing_id == listing.id)
            .where(EquipmentRequest.recipient_id == user.id)
        ).scalars().first()
        if not has_request:
            return jsonify({"error": "Messaging opens after you request this equipment."}), 403
        other_id = listing.seller_id
    conversation = _ensure_conversation(listing.id, user.id, other_id)
    db.session.commit()
    return jsonify({"conversation": conversation.to_client()})


@messages_bp.post("")
@jwt_required()
def send_message():
    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    conversation, error = _load_conversation(data.get("conversationId") or "", user)
    if error:
        return error
    text = (data.get("content") or "").strip()
    if not text:
        return jsonify({"error": "Message cannot be empty."}), 400

    receiver_id = conversation.other_than(user.id)
    message = Message(
        id=new_id("msg"),
        conversation_id=conversation.id,
        sender_id=user.id,
        receiver_id=receiver_id,
        listing_id=conversation.listing_id,
        message_text=text,
    )
    db.session.add(message)
    notify(
        receiver_id,
        "NEW_MESSAGE",
        "New Message",
        f'{user.full_name} messaged you about "{conversation.listing.title if conversation.listing else "a listing"}".',
        "messages",
    )
    db.session.commit()
    on_message_created(message.id)
    return jsonify({"message": message.to_client()}), 201


@messages_bp.get("/conversation/<conversation_id>")
@jwt_required()
def thread(conversation_id):
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    conversation, error = _load_conversation(conversation_id, user)
    if error:
        return error
    rows = db.session.execute(
        select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at)
    ).scalars().all()
    return jsonify({"conversation": conversation.to_client(), "items": [m.to_client() for m in rows]})


@messages_bp.get("/<user_id>")
@jwt_required()
def thread_with_user(user_id):
    me, err = require_active_user(allow_suspended=True)
    if err:
        return err
    other = db.session.get(User, user_id)
    if not other:
        return jsonify({"error": "User not found."}), 404
    rows = db.session.execute(
        select(Message)
        .where(
            or_(
                (Message.sender_id == me.id) & (Message.receiver_id == other.id),
                (Message.sender_id == other.id) & (Message.receiver_id == me.id),
            )
        )
        .order_by(Message.created_at)
    ).scalars().all()
    return jsonify({"items": [m.to_client() for m in rows]})


@messages_bp.put("/<message_id>/read")
@jwt_required()
def mark_read(message_id):
    me, err = require_active_user()
    if err:
        return err
    message = db.session.get(Message, message_id)
    if not message or message.receiver_id != me.id:
        return jsonify({"error": "Message not found."}), 404
    message.is_read = True
    db.session.commit()
    return jsonify({"message": message.to_client()})


@messages_bp.put("/conversation/<conversation_id>/read")
@jwt_required()
def mark_thread_read(conversation_id):
    me, err = require_active_user()
    if err:
        return err
    conversation, error = _load_conversation(conversation_id, me)
    if error:
        return error
    rows = db.session.execute(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .where(Message.receiver_id == me.id)
        .where(Message.is_read.is_(False))
    ).scalars().all()
    for message in rows:
        message.is_read = True
    db.session.commit()
    return jsonify({"ok": True, "updated": len(rows)})
