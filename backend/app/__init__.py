"""ArogyaX Flask application factory."""

import tempfile
from pathlib import Path

from flask import Flask, jsonify
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from .config import Config
from .extensions import cors, db, jwt, limiter, migrate


def create_app(config_object=Config, testing=False):
    app = Flask(__name__)
    app.config.from_object(config_object)
    if testing:
        app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_ENGINE_OPTIONS={},
            RATELIMIT_ENABLED=False,
            JWT_COOKIE_SECURE=False,
            SERVE_FRONTEND=False,
            AI_DISABLE_EMBEDDINGS=True,
            # Tests must not call a real Gemini key from the local .env.
            GEMINI_API_KEY="your_api_key_here",
            # Tests must not load the local YOLO weights either.
            AI_MODELS_FOLDER=str(Path(tempfile.gettempdir()) / "arogyax_test_no_models"),
        )

    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        origins=app.config["CORS_ORIGINS"],
        supports_credentials=app.config["CORS_SUPPORTS_CREDENTIALS"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    jwt.init_app(app)
    limiter.init_app(app)

    upload_dir = Path(app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / "listings").mkdir(parents=True, exist_ok=True)
    (upload_dir / "verification").mkdir(parents=True, exist_ok=True)
    (upload_dir / "equipment" / "technician_documents").mkdir(parents=True, exist_ok=True)

    from . import models  # noqa: F401  (register mappers)
    from .routes import (
        admin_ai_bp,
        admin_bp,
        admin_equipment_bp,
        ai_bp,
        auth_bp,
        bootstrap_bp,
        equipment_bp,
        features_bp,
        listings_bp,
        messages_bp,
        reports_bp,
        requests_bp,
        wishlist_bp,
    )
    from .routes.bootstrap import register_frontend_routes

    for bp in (
        bootstrap_bp,
        auth_bp,
        features_bp,
        listings_bp,
        requests_bp,
        wishlist_bp,
        messages_bp,
        reports_bp,
        admin_bp,
        ai_bp,
        admin_ai_bp,
        equipment_bp,
        admin_equipment_bp,
    ):
        app.register_blueprint(bp)

    if app.config.get("SERVE_FRONTEND"):
        register_frontend_routes(app)

    if app.config.get("AROGYAX_ENABLE_SCHEDULER") and not testing:
        _start_scheduler(app)

    _register_security_headers(app)
    _register_error_handlers(app)
    _register_jwt_errors(app)
    return app


def _start_scheduler(app):
    """Optional APScheduler background jobs (set AROGYAX_ENABLE_SCHEDULER=true)."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger

        from .services.ai import fraud_detection, semantic_search

        scheduler = BackgroundScheduler(daemon=True)

        def weekly_fraud_scan():
            with app.app_context():
                fraud_detection.run_full_scan()

        def nightly_index_sync():
            with app.app_context():
                semantic_search.rebuild_index()

        scheduler.add_job(weekly_fraud_scan, CronTrigger(day_of_week="mon", hour=3))
        scheduler.add_job(nightly_index_sync, CronTrigger(hour=2, minute=30))
        scheduler.start()
        app.extensions["arogyax_scheduler"] = scheduler
    except Exception as exc:
        app.logger.warning("APScheduler disabled: %s", exc)


def _register_security_headers(app):
    @app.after_request
    def _security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response


def _register_error_handlers(app):
    @app.errorhandler(404)
    def _not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def _method(_err):
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(413)
    def _too_large(_err):
        return jsonify({"error": "Upload exceeds the maximum allowed size."}), 413

    @app.errorhandler(422)
    def _unprocessable(err):
        return jsonify({"error": getattr(err, "description", "Unprocessable entity.")}), 422

    @app.errorhandler(429)
    def _rate_limited(_err):
        return jsonify({"error": "Too many requests. Please slow down."}), 429

    @app.errorhandler(HTTPException)
    def _http_exception(err):
        return jsonify({"error": err.description or err.name}), err.code or 500

    @app.errorhandler(SQLAlchemyError)
    def _db_error(err):
        db.session.rollback()
        app.logger.exception("Database error: %s", err)
        return jsonify({"error": "Database operation failed."}), 500

    @app.errorhandler(500)
    def _server_error(err):
        db.session.rollback()
        app.logger.exception("Unhandled server error: %s", err)
        return jsonify({"error": "Internal server error."}), 500


def _register_jwt_errors(app):
    @jwt.invalid_token_loader
    def _invalid(reason):
        return jsonify({"error": f"Invalid token: {reason}"}), 401

    @jwt.unauthorized_loader
    def _missing(reason):
        return jsonify({"error": f"Authentication required: {reason}"}), 401

    @jwt.expired_token_loader
    def _expired(_jh, _payload):
        return jsonify({"error": "Session expired. Please sign in again."}), 401

    @jwt.revoked_token_loader
    def _revoked(_jh, _payload):
        return jsonify({"error": "Session revoked. Please sign in again."}), 401
