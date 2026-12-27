"""Listing catalogue APIs, including moderated creation and image uploads."""

import re
import secrets
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import func, or_, select

from ..extensions import db
from ..models import Category, Listing, ListingImage, User
from ..services.ai import on_listing_activated, on_listing_created, on_listing_deactivated
from ..services.alerts import notify, notify_admins
from ..utils.security import new_code, new_id, optional_identity, require_active_user
from ..utils.validation import validate_listing_payload

listings_bp = Blueprint("listings", __name__, url_prefix="/api/listings")

MAGIC_SIGNATURES = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"RIFF", "image/webp"),
)

PAYLOAD_TO_COLUMN = {
    "title": "title",
    "description": "description",
    "brand": "brand",
    "categoryId": "category_id",
    "condition": "condition",
    "isFree": "is_free",
    "price": "price",
    "quantity": "quantity",
    "city": "city",
    "state": "state",
    "pincode": "pincode",
    "handover": "handover_preference",
}


def to_model_fields(payload):
    return {PAYLOAD_TO_COLUMN[key]: value for key, value in payload.items()}


def current_user():
    identity = get_jwt_identity()
    return db.session.get(User, identity) if identity else None


def sniff_mime(header):
    for signature, mime in MAGIC_SIGNATURES:
        if signature == b"RIFF":
            continue
        if header.startswith(signature):
            return mime
    if header.startswith(b"RIFF"):
        return "image/webp"  # confirmed below by WEBP marker
    return None


def validate_image_file(storage):
    cfg = current_app.config
    storage.stream.seek(0)
    header = storage.stream.read(16)
    storage.stream.seek(0)
    mime = sniff_mime(header)
    if mime == "image/webp" and header[8:12] != b"WEBP":
        mime = None
    if mime not in cfg["ALLOWED_IMAGE_MIMES"] or mime != storage.mimetype:
        return None, "Only JPEG, PNG and WebP images are allowed."
    storage.stream.seek(0, 2)
    size = storage.stream.tell()
    storage.stream.seek(0)
    if size <= 0 or size > cfg["MAX_IMAGE_BYTES"]:
        return None, "Each image must be 5 MB or smaller."
    return mime, None


def save_image_files(files):
    cfg = current_app.config
    saved = []
    for index, storage in enumerate(files):
        if not storage or not storage.filename:
            continue
        mime, error = validate_image_file(storage)
        if error:
            return None, error
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
        safe_name = f"{secrets.token_hex(12)}{ext}"
        target_dir = Path(cfg["UPLOAD_FOLDER"]) / "listings"
        target_dir.mkdir(parents=True, exist_ok=True)
        storage.save(target_dir / safe_name)
        row = ListingImage(id=new_id("img"), image_path=f"listings/{safe_name}", is_cover=(index == 0), position=index)
        row._origin_filename = storage.filename or ""
        saved.append(row)
    return saved, None


def check_listing_photos(files, payload):
    """Validate and save listing photos, then run the photo gate.

    Every listing needs 4 to 5 photos. Each photo must be an original photo
    (not AI-generated, not downloaded) that matches the listing details.
    Returns (images, None) on success, or (None, (response, status)) on failure.
    """
    from ..services.ai import listing_assistant

    min_images = current_app.config.get("MIN_IMAGES_PER_LISTING", 4)
    max_images = current_app.config["MAX_IMAGES_PER_LISTING"]
    for storage in files:
        if not storage or not storage.filename:
            continue
        _, error = validate_image_file(storage)
        if error:
            return None, (jsonify({"error": error}), 400)
    named = [storage for storage in files if storage and storage.filename]
    if len(named) < min_images:
        return None, (
            jsonify({"error": f"Minimum {min_images} photos are required. Add clear photos of the equipment."}),
            400,
        )
    if len(named) > max_images:
        return None, (jsonify({"error": "A maximum of five images is allowed per listing."}), 400)
    images, image_error = save_image_files(named)
    if image_error:
        for image in images or []:
            _delete_image_file(image)
        return None, (jsonify({"error": image_error}), 400)
    photos = [
        {
            "path": str(Path(current_app.config["UPLOAD_FOLDER"]) / image.image_path),
            "filename": getattr(image, "_origin_filename", ""),
        }
        for image in images
    ]
    result = listing_assistant.verify_listing_photos(photos, payload)
    if not result.get("ok"):
        for image in images:
            _delete_image_file(image)
        return None, (jsonify({"error": result.get("error", "Photo check failed.")}), result.get("status", 400))
    return images, None


def _parse_optional_float(raw, name):
    if raw is None or str(raw).strip() == "":
        return None, None
    try:
        return float(raw), None
    except (TypeError, ValueError):
        return None, f"Invalid numeric value for {name}."


def _parse_optional_int(raw, default, name):
    if raw is None or str(raw).strip() == "":
        return default, None
    try:
        return int(raw), None
    except (TypeError, ValueError):
        return None, f"Invalid integer value for {name}."


def apply_filters(query, args):
    q = (args.get("q") or "").strip()
    if q:
        like = f"%{q.lower()}%"
        query = query.where(
            or_(func.lower(Listing.title).like(like), func.lower(Listing.description).like(like), func.lower(Listing.brand).like(like))
        )
    if args.get("categoryId"):
        query = query.where(Listing.category_id == args["categoryId"])
    if args.get("state"):
        query = query.where(Listing.state == args["state"])
    if args.get("city"):
        query = query.where(Listing.city == args["city"])
    pricing = args.get("pricing") or "all"
    if pricing == "free":
        query = query.where(Listing.is_free.is_(True))
    elif pricing == "paid":
        query = query.where(Listing.is_free.is_(False))
    min_price, err = _parse_optional_float(args.get("minPrice"), "minPrice")
    if err:
        return None, err
    if min_price is not None:
        query = query.where(Listing.price >= min_price)
    max_price, err = _parse_optional_float(args.get("maxPrice"), "maxPrice")
    if err:
        return None, err
    if max_price is not None:
        query = query.where(Listing.price <= max_price)
    if args.get("condition"):
        query = query.where(Listing.condition == args["condition"])
    if (args.get("verifiedOnly") or "").lower() in ("1", "true", "yes"):
        query = query.join(User, User.id == Listing.seller_id).where(User.is_verified.is_(True))
    return query, None


def apply_sort(query, sort):
    if sort == "price_asc":
        return query.order_by(Listing.price.asc())
    if sort == "price_desc":
        return query.order_by(Listing.price.desc())
    if sort == "most_viewed":
        return query.order_by(Listing.views.desc())
    return query.order_by(Listing.created_at.desc())


@listings_bp.get("")
def list_listings():
    args = request.args
    query, filter_err = apply_filters(select(Listing).where(Listing.status == "ACTIVE"), args)
    if filter_err:
        return jsonify({"error": filter_err}), 400
    raw_page, page_err = _parse_optional_int(args.get("page"), 1, "page")
    if page_err:
        return jsonify({"error": page_err}), 400
    raw_size, size_err = _parse_optional_int(args.get("pageSize"), 12, "pageSize")
    if size_err:
        return jsonify({"error": size_err}), 400

    total = db.session.execute(select(func.count()).select_from(query.subquery())).scalar() or 0
    page = max(1, raw_page)
    page_size = min(48, max(1, raw_size))
    rows = db.session.execute(
        apply_sort(query, args.get("sort")).limit(page_size).offset((page - 1) * page_size)
    ).scalars().all()
    return jsonify(
        {
            "items": [l.to_client() for l in rows],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": max(1, -(-total // page_size)),
        }
    )


@listings_bp.get("/my-listings")
@jwt_required()
def my_listings():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    rows = db.session.execute(
        select(Listing).where(Listing.seller_id == user.id).order_by(Listing.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [l.to_client() for l in rows]})


@listings_bp.post("")
@jwt_required()
def create_listing():
    user, err = require_active_user()
    if err:
        return err

    if request.mimetype.startswith("multipart/form-data"):
        data = request.form.to_dict(flat=True)
        data["isFree"] = (data.get("isFree") or "").lower() in ("1", "true", "yes")
        files = request.files.getlist("images")
    else:
        data = request.get_json(silent=True) or {}
        files = []

    payload, error = validate_listing_payload(data)
    if error:
        return jsonify({"error": error}), 400
    if not db.session.get(Category, payload["categoryId"]):
        return jsonify({"error": "Unknown equipment category."}), 400

    images, photo_error = check_listing_photos(files, {
        "title": payload.get("title", ""),
        "description": payload.get("description", ""),
        "categoryId": payload.get("categoryId", ""),
        "condition": payload.get("condition", ""),
    })
    if photo_error:
        return photo_error

    listing = Listing(
        id=new_id("lst"),
        listing_code=new_code("LST"),
        seller_id=user.id,
        status="PENDING",
        **to_model_fields(payload),
    )
    db.session.add(listing)
    for image in images:
        image.listing_id = listing.id
        db.session.add(image)
    notify_admins(
        "MODERATION_QUEUE",
        "New Listing Pending Review",
        f'{user.full_name} submitted "{listing.title}" for pre-publication review.',
        "moderation",
    )
    db.session.commit()
    on_listing_created(listing.id)
    return jsonify({"listing": db.session.get(Listing, listing.id).to_client()}), 201


@listings_bp.get("/<listing_id>")
def get_listing(listing_id):
    listing = db.session.get(Listing, listing_id)
    if not listing:
        return jsonify({"error": "Listing not found."}), 404
    user = None
    identity = optional_identity()
    if identity:
        user = db.session.get(User, identity)
    if listing.status != "ACTIVE":
        if not user or (user.id != listing.seller_id and user.role != "ADMIN"):
            return jsonify({"error": "Listing not found."}), 404
    else:
        listing.views += 1
        db.session.commit()
    return jsonify({"listing": listing.to_client()})


@listings_bp.put("/<listing_id>")
@jwt_required()
def update_listing(listing_id):
    user, err = require_active_user()
    if err:
        return err
    listing = db.session.get(Listing, listing_id)
    if not listing or listing.seller_id != user.id:
        return jsonify({"error": "Listing not found or unauthorized."}), 404

    if request.mimetype.startswith("multipart/form-data"):
        data = request.form.to_dict(flat=True)
        data["isFree"] = (data.get("isFree") or "").lower() in ("1", "true", "yes")
        files = request.files.getlist("images")
    else:
        data = request.get_json(silent=True) or {}
        files = []

    payload, error = validate_listing_payload(data)
    if error:
        return jsonify({"error": error}), 400
    if not db.session.get(Category, payload["categoryId"]):
        return jsonify({"error": "Unknown equipment category."}), 400

    images = None
    if any(storage and storage.filename for storage in files):
        images, photo_error = check_listing_photos(files, {
            "title": payload.get("title", ""),
            "description": payload.get("description", ""),
            "categoryId": payload.get("categoryId", ""),
            "condition": payload.get("condition", ""),
        })
        if photo_error:
            return photo_error

    was_active = listing.status == "ACTIVE"
    for field, value in to_model_fields(payload).items():
        setattr(listing, field, value)
    listing.status = "PENDING"
    listing.rejection_reason = ""
    if images is not None:
        for old in list(listing.images):
            _delete_image_file(old)
            db.session.delete(old)
        for image in images:
            image.listing_id = listing.id
            db.session.add(image)
    notify_admins(
        "MODERATION_QUEUE",
        "Updated Listing Pending Review",
        f'"{listing.title}" was updated and awaits moderation.',
        "moderation",
    )
    db.session.commit()
    if was_active:
        on_listing_deactivated(listing.id)
    on_listing_created(listing.id)
    return jsonify({"listing": listing.to_client()})


@listings_bp.delete("/<listing_id>")
@jwt_required()
def delete_listing(listing_id):
    user, err = require_active_user()
    if err:
        return err
    listing = db.session.get(Listing, listing_id)
    if not listing or (listing.seller_id != user.id and user.role != "ADMIN"):
        return jsonify({"error": "Listing not found or unauthorized."}), 404
    was_active = listing.status == "ACTIVE"
    for image in list(listing.images):
        _delete_image_file(image)
    db.session.delete(listing)
    db.session.commit()
    if was_active:
        on_listing_deactivated(listing_id)
    return jsonify({"ok": True})


@listings_bp.put("/<listing_id>/status")
@jwt_required()
def update_status(listing_id):
    user, err = require_active_user()
    if err:
        return err
    listing = db.session.get(Listing, listing_id)
    if not listing or listing.seller_id != user.id:
        return jsonify({"error": "Listing not found or unauthorized."}), 404
    next_status = (request.get_json(silent=True) or {}).get("status")
    allowed = ("ACTIVE", "COMPLETED", "UNAVAILABLE")
    if listing.status not in allowed or next_status not in allowed:
        return jsonify(
            {
                "error": "Server moderation rule: donors may transition only already-approved "
                "listings between ACTIVE, COMPLETED, and UNAVAILABLE."
            }
        ), 409
    # A quarantined or retired equipment unit cannot be reactivated by a donor-side edit.
    from ..services.equipment.scoring import equipment_for_listing

    profile = equipment_for_listing(listing.id)
    if profile and profile.status in ("QUARANTINED", "RETIRED") and next_status == "ACTIVE":
        return jsonify({"error": f"Equipment is {profile.status.lower()}. Only an administrator can release or reactivate it."}), 409
    was_active = listing.status == "ACTIVE"
    listing.status = next_status
    db.session.commit()
    if next_status == "ACTIVE":
        on_listing_activated(listing.id)
    elif was_active:
        on_listing_deactivated(listing.id)
    return jsonify({"listing": listing.to_client()})


def _delete_image_file(image):
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (root / image.image_path).resolve()
    try:
        if target.is_file() and str(target).startswith(str(root)):
            target.unlink()
    except OSError:
        pass
