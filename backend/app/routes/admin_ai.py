"""Admin AI APIs: fraud review queue, demand intelligence, embedding index rebuild, scan triggers.

Fraud flags are decision support only - actions (suspend/ban) remain explicit human decisions
via the existing admin user APIs. Nothing is auto-banned here.
"""

from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import FraudFlag, SearchHistory, User, UserFeedback
from ..services.ai import demand_forecasting, fraud_detection, semantic_search
from .admin import admin_required

admin_ai_bp = Blueprint("admin_ai", __name__, url_prefix="/api/admin/ai")


@admin_ai_bp.get("/fraud-flags")
@admin_required
def list_flags():
    status = (request.args.get("status") or "").strip().upper()
    stmt = db.select(FraudFlag)
    if status in ("OPEN", "REVIEWING", "DISMISSED", "ACTION_TAKEN"):
        stmt = stmt.where(FraudFlag.status == status)
    stmt = stmt.order_by(FraudFlag.risk_score.desc(), FraudFlag.created_at.desc()).limit(200)
    flags = db.session.execute(stmt).scalars().all()
    users = {}
    for flag in flags:
        if flag.user_id and flag.user_id not in users:
            user = db.session.get(User, flag.user_id)
            users[flag.user_id] = {"name": user.full_name if user else "", "email": user.email if user else ""}
    return jsonify({"flags": [flag.to_client() for flag in flags], "users": users})


@admin_ai_bp.get("/fraud-flags/<flag_id>")
@admin_required
def get_flag(flag_id):
    flag = db.session.get(FraudFlag, flag_id)
    if not flag:
        return jsonify({"error": "Fraud flag not found."}), 404
    return jsonify({"flag": flag.to_client()})


@admin_ai_bp.put("/fraud-flags/<flag_id>/review")
@admin_required
def review_flag(flag_id):
    from flask_jwt_extended import get_jwt_identity

    from ..services.alerts import log_audit

    flag = db.session.get(FraudFlag, flag_id)
    if not flag:
        return jsonify({"error": "Fraud flag not found."}), 404
    payload = request.get_json(silent=True) or {}
    status = (payload.get("status") or "").strip().upper()
    if status not in ("OPEN", "REVIEWING", "DISMISSED", "ACTION_TAKEN"):
        return jsonify({"error": "status must be OPEN, REVIEWING, DISMISSED or ACTION_TAKEN."}), 400
    flag.status = status
    flag.review_notes = (payload.get("notes") or "").strip()[:2000]
    flag.reviewed_by = get_jwt_identity()
    from ..models.user import utcnow

    flag.reviewed_at = utcnow()
    log_audit(flag.reviewed_by, "AI_FLAG_REVIEW", "fraud_flag", flag.id, f"status={status}")
    db.session.commit()
    return jsonify({"flag": flag.to_client()})


@admin_ai_bp.post("/fraud-scan")
@admin_required
def run_scan():
    scope = (request.args.get("scope") or "full").strip().lower()
    if scope == "anomalies":
        return jsonify(fraud_detection.anomaly_scores())
    return jsonify(fraud_detection.run_full_scan())


@admin_ai_bp.get("/demand/overview")
@admin_required
def demand_overview():
    return jsonify(demand_forecasting.overview())


@admin_ai_bp.post("/demand/forecast")
@admin_required
def demand_forecast():
    payload = request.get_json(silent=True) or {}
    try:
        raw_months = int(payload.get("months") if payload.get("months") is not None else 3)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid integer value for months."}), 400
    months = max(1, min(raw_months, 6))
    persist = bool(payload.get("persist", True))
    return jsonify(demand_forecasting.forecast(months_ahead=months, persist=persist))


@admin_ai_bp.get("/demand/regions")
@admin_required
def demand_regions():
    return jsonify(demand_forecasting.regions())


@admin_ai_bp.get("/demand/shortages")
@admin_required
def demand_shortages():
    return jsonify(demand_forecasting.shortages())


@admin_ai_bp.post("/embeddings/rebuild")
@admin_required
def rebuild_embeddings():
    result = semantic_search.rebuild_index()
    if not result.get("rebuilt"):
        return jsonify(result), 503
    return jsonify(result)


@admin_ai_bp.get("/searches")
@admin_required
def recent_searches():
    rows = db.session.execute(
        db.select(SearchHistory).order_by(SearchHistory.created_at.desc()).limit(100)
    ).scalars().all()
    return jsonify({"searches": [row.to_client() for row in rows]})


@admin_ai_bp.get("/feedback/summary")
@admin_required
def feedback_summary():
    from sqlalchemy import func

    rows = db.session.execute(
        db.select(UserFeedback.feedback_type, func.count(UserFeedback.id))
        .group_by(UserFeedback.feedback_type)
    ).all()
    total = sum(count for _, count in rows)
    return jsonify({
        "byType": {ftype: count for ftype, count in rows},
        "total": total,
        "mlThreshold": 40,
        "mlRankingEligible": total >= 40,
    })
