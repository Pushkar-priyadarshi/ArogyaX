"""AI APIs: listing assistant, recommendations, preferences, NL search, chatbot, feedback."""

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required

from ..services.ai import chatbot, listing_assistant, matching_engine, semantic_search
from ..utils.security import optional_identity, require_active_user

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


def _identity():
    return optional_identity()


def _parse_int(raw, default, name):
    if raw is None or str(raw).strip() == "":
        return default, None
    try:
        return int(raw), None
    except (TypeError, ValueError):
        return None, f"Invalid integer value for {name}."


def _parse_float(raw, default, name):
    if raw is None or str(raw).strip() == "":
        return default, None
    try:
        return float(raw), None
    except (TypeError, ValueError):
        return None, f"Invalid numeric value for {name}."


@ai_bp.get("/status")
def ai_status():
    _, gemini_error = listing_assistant.gemini_client()
    yolo_path = listing_assistant._yolo_model_path()
    return jsonify({
        "gemini": {"configured": not gemini_error, "reason": gemini_error},
        "embeddingModel": semantic_search.model_status(),
        "mlRanking": matching_engine.ml_rank_available(),
        "yolo": {"available": bool(yolo_path)},
        "schedulerActive": "arogyax_scheduler" in current_app.extensions,
    })


@ai_bp.post("/listing/analyse-image")
@jwt_required()
def analyse_image():
    user, err = require_active_user()
    if err:
        return err
    file_storage = request.files.get("image")
    if not file_storage or not file_storage.filename:
        return jsonify({"error": "Attach an image file named 'image'."}), 400
    context = {
        "title": request.form.get("title", ""),
        "brand": request.form.get("brand", ""),
        "condition": request.form.get("condition", ""),
        "categoryId": request.form.get("categoryId", ""),
        "notes": request.form.get("notes", ""),
    }
    result = listing_assistant.analyze_image(file_storage, user.id, context)
    if not result.get("ok"):
        return jsonify({"error": result.get("error", "Analysis failed.")}), result.get("status", 400)
    return jsonify(result)


@ai_bp.post("/listing/generate-description")
@ai_bp.post("/listing/regenerate-description")
@jwt_required()
def generate_description():
    user, err = require_active_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    result = listing_assistant.generate_description(payload, user.id)
    if not result.get("ok"):
        return jsonify({"error": result.get("error", "Could not draft description.")}), result.get("status", 400)
    return jsonify(result)


@ai_bp.get("/recommendations")
@ai_bp.get("/matches")
@jwt_required()
def recommendations():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    raw_limit, limit_err = _parse_int(request.args.get("limit"), 12, "limit")
    if limit_err:
        return jsonify({"error": limit_err}), 400
    limit = max(1, min(raw_limit, 30))
    items, meta = matching_engine.recommend_for_user(user.id, limit=limit)
    return jsonify({"items": items, "meta": meta})


@ai_bp.get("/preferences")
@jwt_required()
def get_preferences():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    pref = matching_engine.get_or_infer_preference(user.id)
    return jsonify({"preference": pref.to_client() if pref else None, "weights": matching_engine.get_weights()})


@ai_bp.post("/preferences")
@jwt_required()
def save_preferences():
    user, err = require_active_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    pref = matching_engine.save_preference(user.id, payload)
    return jsonify({"preference": pref.to_client()})


@ai_bp.post("/search")
def nl_search():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or "").strip()
    if not query:
        return jsonify({"error": "query is required."}), 400
    raw_limit, limit_err = _parse_int(payload.get("limit"), 12, "limit")
    if limit_err:
        return jsonify({"error": limit_err}), 400
    result = semantic_search.search(
        query,
        limit=max(1, min(raw_limit, 30)),
        filters=payload.get("filters") or {},
        user_id=_identity(),
    )
    return jsonify(result)


@ai_bp.post("/chat")
def chat():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()
    session_id = (payload.get("sessionId") or "").strip()[:64]
    language = (payload.get("language") or "en").strip().lower()[:2]
    user_id = _identity()
    if not session_id:
        session_id = user_id or "guest"
    result = chatbot.chat(message, user_id, session_id, language)
    if not result.get("ok"):
        return jsonify({k: v for k, v in result.items() if k != "status"}), result.get("status", 400)
    return jsonify(result)


@ai_bp.get("/chat/history")
def chat_history():
    session_id = (request.args.get("sessionId") or _identity() or "guest").strip()[:64]
    return jsonify({"messages": chatbot.history(session_id)})


@ai_bp.delete("/chat/history")
def chat_history_clear():
    session_id = (request.args.get("sessionId") or _identity() or "guest").strip()[:64]
    return jsonify({"deleted": chatbot.clear_history(session_id)})


@ai_bp.post("/feedback")
@jwt_required()
def feedback():
    user, err = require_active_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    score, score_err = _parse_float(payload.get("matchScore"), 0.0, "matchScore")
    if score_err:
        return jsonify({"error": score_err}), 400
    row = matching_engine.record_feedback(
        user.id,
        (payload.get("listingId") or "").strip(),
        (payload.get("feedbackType") or "").strip().upper(),
        score,
    )
    if row is None:
        return jsonify({"error": "listingId and a valid feedbackType (CLICK|REQUEST|COMPLETED|DISMISS) are required."}), 400
    return jsonify({"feedback": row.to_client()})
