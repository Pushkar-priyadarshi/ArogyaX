"""Smart equipment matching: configurable weighted scoring + optional ML re-ranking.

Stage 1 (always active): transparent weighted score 0-100 with per-factor explanations.
Stage 2 (activated only when real interaction feedback exists): logistic re-ranker
trained on recorded user feedback. Never fabricates training data.
"""

import math

from ...extensions import db
from ...models import (
    Category,
    EquipmentRequest,
    Listing,
    Notification,
    RecipientPreference,
    User,
    UserFeedback,
    utcnow,
)
from ...utils.security import new_id
from ..alerts import notify

DEFAULT_WEIGHTS = {
    "category": 0.30,
    "proximity": 0.25,
    "budget": 0.20,
    "condition": 0.10,
    "requirement": 0.10,
    "verified": 0.05,
}

MIN_ALERT_SCORE = 60.0
MIN_FEEDBACK_FOR_ML = 40  # honest threshold before claiming any learned ranking


def get_weights():
    import json
    import os

    raw = os.environ.get("AROGYAX_MATCH_WEIGHTS")
    if raw:
        try:
            custom = json.loads(raw)
            weights = dict(DEFAULT_WEIGHTS)
            weights.update({k: float(v) for k, v in custom.items() if k in weights})
            total = sum(weights.values()) or 1.0
            return {k: v / total for k, v in weights.items()}
        except (ValueError, TypeError):
            pass
    return dict(DEFAULT_WEIGHTS)


def proximity_score(listing, pref):
    """Tiered location proximity from real city/state strings only (no invented coordinates)."""
    if pref.preferred_city and listing.city and listing.city.lower() == pref.preferred_city.lower():
        return 1.0, "same city"
    if pref.preferred_state and listing.state and listing.state.lower() == pref.preferred_state.lower():
        return 0.6, "same state"
    if pref.preferred_state or pref.preferred_city:
        return 0.2, "different region"
    return 0.5, "no location preference"


def budget_score(listing, pref):
    if listing.is_free:
        if pref.free_equipment_only:
            return 1.0, "free (matches free-only preference)"
        return 0.95, "free"
    if pref.free_equipment_only:
        return 0.0, "paid listing conflicts with free-only preference"
    price = float(listing.price or 0)
    if not pref.maximum_budget or pref.maximum_budget <= 0:
        return 0.7, "within any budget (no cap set)"
    if price <= pref.maximum_budget:
        ratio = price / pref.maximum_budget
        return 1.0 - 0.4 * ratio, f"₹{price:,.0f} within ₹{pref.maximum_budget:,.0f} budget"
    overshoot = (price - pref.maximum_budget) / pref.maximum_budget
    return max(0.0, 0.3 - overshoot), f"₹{price:,.0f} exceeds budget"


def condition_score(listing, pref):
    wanted = [c.strip() for c in (pref.preferred_conditions or "").split(",") if c.strip()]
    if not wanted:
        return 0.7, "no condition preference"
    if listing.condition in wanted:
        return 1.0, f"condition {listing.condition} preferred"
    return 0.3, f"condition {listing.condition} not in preferences"


def requirement_score(listing, pref, requests_by_category):
    """Relevance from the recipient's real historical requests per category."""
    total = sum(requests_by_category.values()) or 0
    hits = requests_by_category.get(listing.category_id, 0)
    if not total:
        return 0.5, "no request history yet"
    score = 0.4 + 0.6 * (hits / max(1, total))
    return min(1.0, score), f"{hits} prior request(s) in this category"


def score_listing(listing, pref, seller, requests_by_category, weights=None):
    weights = weights or get_weights()
    reasons = []

    if pref.preferred_categories:
        wanted = {c.strip() for c in (pref.preferred_categories or "").split(",") if c.strip()}
        category = 1.0 if listing.category_id in wanted else 0.15
        reasons.append(
            "category matches your saved requirement" if category == 1.0 else "category not in your saved requirements"
        )
    else:
        category = 0.6
        reasons.append("no category preference saved (neutral score)")

    prox, prox_reason = proximity_score(listing, pref)
    reasons.append(f"location: {prox_reason}")
    budget, budget_reason = budget_score(listing, pref)
    reasons.append(f"budget: {budget_reason}")
    cond, cond_reason = condition_score(listing, pref)
    reasons.append(f"condition: {cond_reason}")
    req, req_reason = requirement_score(listing, pref, requests_by_category)
    reasons.append(f"requirement relevance: {req_reason}")
    is_verified = bool(seller and seller.is_verified)
    verified = 1.0 if is_verified else 0.3
    if is_verified:
        reasons.append("donor is verified")
    elif pref.verified_donor_only:
        verified = 0.0
        reasons.append("donor not verified (you asked for verified donors only)")
    else:
        reasons.append("donor not yet verified")

    raw = (
        weights["category"] * category
        + weights["proximity"] * prox
        + weights["budget"] * budget
        + weights["condition"] * cond
        + weights["requirement"] * req
        + weights["verified"] * verified
    )
    return round(raw * 100, 1), reasons


def _requests_by_category(user_id):
    rows = db.session.execute(
        db.select(Listing.category_id, db.func.count(EquipmentRequest.id))
        .join(Listing, Listing.id == EquipmentRequest.listing_id)
        .where(EquipmentRequest.recipient_id == user_id)
        .group_by(Listing.category_id)
    ).all()
    return {r[0]: r[1] for r in rows}


def ml_rank_available():
    count = db.session.execute(db.select(db.func.count(UserFeedback.id))).scalar() or 0
    return count >= MIN_FEEDBACK_FOR_ML, count


def ml_rerank(candidates):
    """Stage 2 re-ranking trained on real feedback only. Returns candidates unchanged
    (with mlApplied=False) when insufficient interaction data exists."""
    available, count = ml_rank_available()
    if not available or not candidates:
        return candidates, False, count
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression

        rows = db.session.execute(
            db.select(UserFeedback.match_score, UserFeedback.feedback_type)
        ).all()
        X = np.array([[float(r[0])] for r in rows])
        y = np.array([1 if r[1] in ("REQUEST", "COMPLETED") else 0 for r in rows])
        if len(set(y.tolist())) < 2:
            return candidates, False, count
        model = LogisticRegression(max_iter=200).fit(X, y)
        scores = np.array([[c["score"]] for c in candidates])
        probs = model.predict_proba(scores)[:, 1]
        for candidate, prob in zip(candidates, probs):
            candidate["mlScore"] = round(float(prob), 3)
        candidates.sort(key=lambda c: (c["mlScore"], c["score"]), reverse=True)
        return candidates, True, count
    except Exception:  # pragma: no cover - degrade honestly to stage 1
        return candidates, False, count


def get_or_infer_preference(user_id):
    pref = db.session.execute(
        db.select(RecipientPreference).where(RecipientPreference.user_id == user_id)
    ).scalar_one_or_none()
    return pref


def recommend_for_user(user_id, limit=12):
    user = db.session.get(User, user_id)
    if not user:
        return [], {"error": "User not found."}
    pref = get_or_infer_preference(user_id)
    if pref is None:
        pref = RecipientPreference(
            id=new_id("pref"), user_id=user_id,
            preferred_city=user.city or "", preferred_state=user.state or "",
        )
        # transient (not persisted) neutral preference from the account profile
    weights = get_weights()
    requests_by_cat = _requests_by_category(user_id)

    rows = db.session.execute(
        db.select(Listing).where(Listing.status == "ACTIVE").order_by(Listing.created_at.desc()).limit(200)
    ).scalars().all()

    candidates = []
    for listing in rows:
        if listing.seller_id == user_id:
            continue
        if pref.verified_donor_only and not (listing.seller and listing.seller.is_verified):
            continue
        score, reasons = score_listing(listing, pref, listing.seller, requests_by_cat, weights)
        candidates.append(
            {
                "listing": listing.to_client(),
                "score": score,
                "reasons": reasons,
            }
        )
    candidates.sort(key=lambda c: c["score"], reverse=True)
    candidates, ml_applied, feedback_count = ml_rerank(candidates[: limit * 3])
    result = candidates[:limit]
    meta = {
        "weights": weights,
        "mlApplied": ml_applied,
        "feedbackCount": feedback_count,
        "mlThreshold": MIN_FEEDBACK_FOR_ML,
        "preferenceSaved": db.session.execute(
            db.select(RecipientPreference.id).where(RecipientPreference.user_id == user_id)
        ).scalar_one_or_none() is not None,
    }
    return result, meta


def save_preference(user_id, data):
    pref = db.session.execute(
        db.select(RecipientPreference).where(RecipientPreference.user_id == user_id)
    ).scalar_one_or_none()
    if pref is None:
        pref = RecipientPreference(id=new_id("pref"), user_id=user_id)
        db.session.add(pref)
    categories = data.get("preferredCategories") or []
    if categories:
        valid = {c.id for c in db.session.execute(db.select(Category)).scalars().all()}
        categories = [c for c in categories if c in valid]
    pref.preferred_categories = ",".join(categories)
    pref.preferred_city = (data.get("preferredCity") or "").strip()[:80]
    pref.preferred_state = (data.get("preferredState") or "").strip()[:80]
    try:
        pref.maximum_budget = max(0.0, float(data.get("maximumBudget") or 0))
    except (TypeError, ValueError):
        pref.maximum_budget = 0.0
    pref.free_equipment_only = bool(data.get("freeEquipmentOnly"))
    conditions = data.get("preferredConditions") or []
    pref.preferred_conditions = ",".join(c for c in conditions if c in ("New", "Like New", "Good", "Fair"))
    pref.verified_donor_only = bool(data.get("verifiedDonorOnly"))
    if "matchAlertsEnabled" in data:
        pref.match_alerts_enabled = bool(data.get("matchAlertsEnabled"))
    db.session.commit()
    return pref


def generate_match_alerts(listing_id):
    """Called when a listing becomes ACTIVE: notify eligible opted-in recipients (deduplicated)."""
    listing = db.session.get(Listing, listing_id)
    if not listing or listing.status != "ACTIVE":
        return {"notified": 0, "listing": None}

    prefs = db.session.execute(
        db.select(RecipientPreference).where(RecipientPreference.match_alerts_enabled.is_(True))
    ).scalars().all()
    weights = get_weights()
    notified = 0
    for pref in prefs:
        if pref.user_id == listing.seller_id:
            continue
        recipient = db.session.get(User, pref.user_id)
        if not recipient or recipient.is_suspended:
            continue
        if pref.verified_donor_only and not (listing.seller and listing.seller.is_verified):
            continue
        requests_by_cat = _requests_by_category(pref.user_id)
        score, reasons = score_listing(listing, pref, listing.seller, requests_by_cat, weights)
        if score < MIN_ALERT_SCORE:
            continue
        link = f"match:{listing.id}"
        already = db.session.execute(
            db.select(Notification.id)
            .where(Notification.user_id == pref.user_id)
            .where(Notification.type == "MATCH_ALERT")
            .where(Notification.link == link)
        ).scalar_one_or_none()
        if already:
            continue
        notify(
            pref.user_id,
            "MATCH_ALERT",
            f"New Match ({score:.0f}%)",
            f'"{listing.title}" in {listing.city} matches your saved requirements: {reasons[0]}.',
            link,
        )
        notified += 1
    db.session.commit()
    return {"notified": notified, "listing": listing.id}


def record_feedback(user_id, listing_id, feedback_type, match_score=0.0):
    if feedback_type not in ("CLICK", "REQUEST", "COMPLETED", "DISMISS"):
        return None
    feedback = UserFeedback(
        id=new_id("fb"),
        user_id=user_id,
        recommendation_id=listing_id,
        feedback_type=feedback_type,
        match_score=match_score or 0.0,
    )
    db.session.add(feedback)
    db.session.commit()
    return feedback
