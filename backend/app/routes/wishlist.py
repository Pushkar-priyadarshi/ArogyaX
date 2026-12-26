"""Wishlist APIs."""

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import select

from ..extensions import db
from ..models import Listing, Wishlist
from ..utils.security import new_id, require_active_user

wishlist_bp = Blueprint("wishlist", __name__, url_prefix="/api/wishlist")


@wishlist_bp.get("")
@jwt_required()
def list_wishlist():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(Wishlist).where(Wishlist.user_id == user.id).order_by(Wishlist.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [w.to_client() for w in rows]})


@wishlist_bp.post("/<listing_id>")
@jwt_required()
def add(listing_id):
    user, err = require_active_user()
    if err:
        return err
    listing = db.session.get(Listing, listing_id)
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    existing = db.session.execute(
        select(Wishlist).where(Wishlist.user_id == user.id, Wishlist.listing_id == listing_id)
    ).scalar_one_or_none()
    if existing:
        return jsonify({"error": "Already in your wishlist.", "wishlist": existing.to_client()}), 409
    entry = Wishlist(id=new_id("wish"), user_id=user.id, listing_id=listing_id)
    db.session.add(entry)
    db.session.commit()
    return jsonify({"wishlist": entry.to_client()}), 201


@wishlist_bp.delete("/<listing_id>")
@jwt_required()
def remove(listing_id):
    user, err = require_active_user()
    if err:
        return err
    entry = db.session.execute(
        select(Wishlist).where(Wishlist.user_id == user.id, Wishlist.listing_id == listing_id)
    ).scalar_one_or_none()
    if not entry:
        return jsonify({"error": "Wishlist entry not found."}), 404
    db.session.delete(entry)
    db.session.commit()
    return jsonify({"ok": True})
