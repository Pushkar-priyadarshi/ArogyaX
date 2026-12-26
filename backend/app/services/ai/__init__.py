"""AI service hooks with honest failure isolation (called from listing/message routes)."""

from flask import current_app


def _safe(label, fn, results):
    try:
        results[label] = fn()
    except Exception as exc:  # AI hooks must never break core flows
        current_app.logger.warning("AI hook %s failed: %s", label, exc)
        results[label] = {"error": str(exc)[:200]}


def on_listing_activated(listing_id):
    """Listing became ACTIVE: match alerts, embedding sync, duplicate scan."""
    from . import fraud_detection, matching_engine, semantic_search

    from .. import community

    results = {}
    _safe("alerts", lambda: matching_engine.generate_match_alerts(listing_id), results)
    _safe("savedSearch", lambda: community.notify_saved_search_matches(listing_id), results)
    _safe("embedding", lambda: semantic_search.sync_listing(listing_id), results)
    _safe("fraudScan", lambda: fraud_detection.scan_listing_duplicates(listing_id), results)
    return results


def on_listing_deactivated(listing_id):
    """Listing is no longer ACTIVE: drop it from the semantic search FAISS index."""
    from . import semantic_search

    results = {}
    _safe("embedding", lambda: semantic_search.remove_listing(listing_id), results)
    return results


def on_listing_created(listing_id):
    """New listing (PENDING): duplicate/fraud signal scan only."""
    from . import fraud_detection

    results = {}
    _safe("fraudScan", lambda: fraud_detection.scan_listing_duplicates(listing_id), results)
    return results


def on_message_created(message_id):
    from . import fraud_detection

    results = {}
    _safe("messageScan", lambda: fraud_detection.scan_message(message_id), results)
    return results


def on_request_created(user_id, listing_id):
    """Feed real equipment request signals into Stage-2 ML ranking."""
    from . import matching_engine

    results = {}
    _safe("feedback", lambda: matching_engine.record_feedback(user_id, listing_id, "REQUEST", 75.0), results)
    return results


def on_request_completed(user_id, listing_id):
    """Feed completed handover signals into Stage-2 ML ranking."""
    from . import matching_engine

    results = {}
    _safe("feedback", lambda: matching_engine.record_feedback(user_id, listing_id, "COMPLETED", 100.0), results)
    return results
