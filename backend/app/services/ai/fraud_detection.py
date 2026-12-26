"""Fraud & suspicious activity detection: rules-first, Isolation Forest as secondary signal.

Every output is a risk score + human-readable evidence for administrator review.
Nothing here automatically bans users or rejects listings.
"""

import re

from ...extensions import db
from ...models import FraudFlag, Listing, ListingImage, Message, User
from ...utils.security import new_id

DUPLICATE_IMAGE_HAMMING = 6      # phash distance <= 6 => near-identical image
SIMILAR_TEXT_THRESHOLD = 90.0    # rapidfuzz token_set_ratio
SCAM_PATTERNS = [
    (r"\b(advance|advance payment|pay advance)\b.*\b(upi|paytm|phonepe|bank|transfer)\b", "advance payment request outside platform"),
    (r"\b(upi id|paytm number|bank account|account number|ifsc)\b", "external payment details"),
    (r"\b(otp|one time password)\b", "OTP request (credential harvesting risk)"),
    (r"\b(click|visit)\b.*(http|www\.|\.com|\.in/)\b", "external link"),
    (r"\b(aadhaar|pan card|pan number)\b", "sensitive identity document request"),
    (r"\bprocessing fee|registration fee|refundable deposit\b", "fee request"),
]
EXCESSIVE_LISTINGS = 15
EXCESSIVE_REQUESTS = 25


def _existing_flag(detection_type, user_id=None, listing_id=None, message_id=None):
    return db.session.execute(
        db.select(FraudFlag)
        .where(FraudFlag.detection_type == detection_type)
        .where(FraudFlag.user_id == user_id)
        .where(FraudFlag.listing_id == listing_id)
        .where(FraudFlag.message_id == message_id)
    ).scalars().first()


def _add_flag(detection_type, risk_score, evidence, user_id=None, listing_id=None, message_id=None):
    existing = _existing_flag(detection_type, user_id, listing_id, message_id)
    if existing:
        existing.risk_score = max(existing.risk_score, risk_score)
        existing.evidence = evidence
        if existing.status in ("DISMISSED",):
            return None
        return existing
    flag = FraudFlag(
        id=new_id("ff"),
        user_id=user_id,
        listing_id=listing_id,
        message_id=message_id,
        risk_score=round(risk_score, 1),
        detection_type=detection_type,
        evidence=evidence,
        status="OPEN",
    )
    db.session.add(flag)
    return flag


def scan_listing_duplicates(listing_id):
    """Compare one listing against all others: perceptual image hash + fuzzy text similarity."""
    from rapidfuzz import fuzz
    from flask import current_app

    listing = db.session.get(Listing, listing_id)
    if not listing:
        return []
    created = []

    cover = _cover_path(listing)
    listing_hash = None
    if cover:
        listing_hash = _phash(cover, current_app.config["UPLOAD_FOLDER"])

    others = db.session.execute(
        db.select(Listing).where(Listing.id != listing.id).order_by(Listing.created_at.desc()).limit(300)
    ).scalars().all()

    for other in others:
        text_sim = fuzz.token_set_ratio(
            f"{listing.title} {listing.description}".lower(),
            f"{other.title} {other.description}".lower(),
        )
        if text_sim >= SIMILAR_TEXT_THRESHOLD:
            same_seller = other.seller_id == listing.seller_id
            evidence = (
                f"Description/title {text_sim:.0f}% similar to listing {other.id} "
                f"({'same seller' if same_seller else 'DIFFERENT seller account'})."
            )
            risk = min(95.0, text_sim * (0.7 if same_seller else 0.95))
            flag = _add_flag("SIMILAR_TEXT", risk, evidence, user_id=listing.seller_id, listing_id=listing.id)
            if flag:
                created.append(flag)

        if listing_hash is not None:
            other_hash = _phash(_cover_path(other), current_app.config["UPLOAD_FOLDER"])
            if other_hash is not None:
                distance = listing_hash - other_hash
                if distance <= DUPLICATE_IMAGE_HAMMING:
                    same_seller = other.seller_id == listing.seller_id
                    evidence = (
                        f"Cover photo near-identical to listing {other.id} "
                        f"(phash distance {distance}); {'same seller' if same_seller else 'posted from a DIFFERENT account'}."
                    )
                    risk = 70.0 if same_seller else 92.0
                    flag = _add_flag("DUPLICATE_IMAGE", risk, evidence, user_id=listing.seller_id, listing_id=listing.id)
                    if flag:
                        created.append(flag)
    db.session.commit()
    return created


def _cover_path(listing):
    if not listing:
        return None
    images = db.session.execute(
        db.select(ListingImage).where(ListingImage.listing_id == listing.id)
    ).scalars().all()
    if not images:
        return None
    cover = next((i for i in images if i.is_cover), images[0])
    return cover.image_path


def _phash(image_path, upload_root):
    if not image_path:
        return None
    try:
        import imagehash
        from PIL import Image
        from pathlib import Path

        full = Path(upload_root) / image_path
        if not full.is_file():
            return None
        with Image.open(full) as img:
            return imagehash.phash(img)
    except Exception:
        return None


def scan_message(message_id):
    """Rule-based scam pattern scan of a single message. Never auto-blocks."""
    message = db.session.get(Message, message_id)
    if not message:
        return None
    text = (message.message_text or "").lower()
    hits = []
    for pattern, label in SCAM_PATTERNS:
        if re.search(pattern, text):
            hits.append(label)
    if not hits:
        return None
    risk = min(95.0, 35.0 + 20.0 * len(hits))
    evidence = "Message matched scam patterns: " + "; ".join(hits)
    flag = _add_flag("SCAM_MESSAGE", risk, evidence, user_id=message.sender_id, message_id=message.id)
    db.session.commit()
    return flag


def scan_account(user_id):
    """Rule-based account heuristics: volume anomalies and duplicate contact data."""
    user = db.session.get(User, user_id)
    if not user:
        return []
    created = []
    listings_count = db.session.execute(
        db.select(db.func.count(Listing.id)).where(Listing.seller_id == user.id)
    ).scalar() or 0
    rejected_count = db.session.execute(
        db.select(db.func.count(Listing.id)).where(Listing.seller_id == user.id).where(Listing.status == "REJECTED")
    ).scalar() or 0
    if listings_count >= EXCESSIVE_LISTINGS:
        flag = _add_flag(
            "ACCOUNT_PATTERN",
            min(80.0, 40.0 + listings_count),
            f"Account created {listings_count} listings ({rejected_count} rejected).",
            user_id=user.id,
        )
        if flag:
            created.append(flag)
    if rejected_count >= 5 and listings_count and rejected_count / max(1, listings_count) > 0.5:
        flag = _add_flag(
            "ACCOUNT_PATTERN",
            75.0,
            f"High rejection ratio: {rejected_count}/{listings_count} listings rejected by moderation.",
            user_id=user.id,
        )
        if flag:
            created.append(flag)
    phone_twins = db.session.execute(
        db.select(User.id).where(User.phone == user.phone).where(User.id != user.id)
    ).scalars().all()
    if phone_twins:
        flag = _add_flag(
            "ACCOUNT_PATTERN",
            65.0,
            f"Same phone number used by {len(phone_twins) + 1} accounts.",
            user_id=user.id,
        )
        if flag:
            created.append(flag)
    db.session.commit()
    return created


def anomaly_scores():
    """Isolation Forest over per-account activity features — only when enough real data exists."""
    users = db.session.execute(db.select(User)).scalars().all()
    if len(users) < 30:
        return {"available": False, "reason": f"Isolation Forest needs >=30 accounts with activity; found {len(users)}.", "scores": []}
    try:
        import numpy as np
        from sklearn.ensemble import IsolationForest

        features = []
        ids = []
        for user in users:
            listings_count = db.session.execute(
                db.select(db.func.count(Listing.id)).where(Listing.seller_id == user.id)
            ).scalar() or 0
            rejected = db.session.execute(
                db.select(db.func.count(Listing.id)).where(Listing.seller_id == user.id).where(Listing.status == "REJECTED")
            ).scalar() or 0
            age_days = max(1, ((utcnow_now() - user.created_at).days if user.created_at else 1))
            features.append([listings_count, rejected, listings_count / age_days, age_days])
            ids.append(user.id)
        X = np.array(features, dtype=float)
        model = IsolationForest(random_state=42, contamination="auto").fit(X)
        raw = -model.score_samples(X)  # higher = more anomalous
        lo, hi = float(raw.min()), float(raw.max())
        scores = []
        for uid, value in zip(ids, raw):
            normalised = 0.0 if hi <= lo else (float(value) - lo) / (hi - lo)
            scores.append({"userId": uid, "anomalyScore": round(normalised * 100, 1)})
        scores.sort(key=lambda s: s["anomalyScore"], reverse=True)
        return {"available": True, "reason": "", "scores": scores[:20], "note": "Unsupervised anomaly signal only - NOT confirmed fraud."}
    except Exception as exc:
        return {"available": False, "reason": f"Isolation Forest unavailable: {exc}", "scores": []}


def utcnow_now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(tzinfo=None)


def run_full_scan():
    """Admin-triggered sweep across recent listings, users and messages."""
    results = {"listings": 0, "accounts": 0, "messages": 0}
    recent_listings = db.session.execute(
        db.select(Listing.id).order_by(Listing.created_at.desc()).limit(100)
    ).scalars().all()
    for listing_id in recent_listings:
        results["listings"] += len(scan_listing_duplicates(listing_id))
    users = db.session.execute(db.select(User.id)).scalars().all()
    for user_id in users:
        results["accounts"] += len(scan_account(user_id))
    recent_messages = db.session.execute(
        db.select(Message.id).order_by(Message.created_at.desc()).limit(200)
    ).scalars().all()
    for message_id in recent_messages:
        if scan_message(message_id):
            results["messages"] += 1
    db.session.commit()
    return results
