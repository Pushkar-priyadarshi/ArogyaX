"""AI feature tables: preferences, embeddings metadata, analyses, fraud, search, forecasts, feedback, chat."""

from ..extensions import db
from .user import utcnow


class RecipientPreference(db.Model):
    __tablename__ = "recipient_preferences"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, unique=True, index=True)
    preferred_categories = db.Column(db.Text, nullable=False, default="")  # comma-separated category ids
    preferred_city = db.Column(db.String(80), nullable=False, default="")
    preferred_state = db.Column(db.String(80), nullable=False, default="")
    maximum_budget = db.Column(db.Float, nullable=False, default=0.0)  # 0 = no budget cap
    free_equipment_only = db.Column(db.Boolean, nullable=False, default=False)
    preferred_conditions = db.Column(db.String(120), nullable=False, default="")  # comma-separated
    verified_donor_only = db.Column(db.Boolean, nullable=False, default=False)
    match_alerts_enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "preferredCategories": [c for c in (self.preferred_categories or "").split(",") if c],
            "preferredCity": self.preferred_city,
            "preferredState": self.preferred_state,
            "maximumBudget": self.maximum_budget or 0,
            "freeEquipmentOnly": bool(self.free_equipment_only),
            "preferredConditions": [c for c in (self.preferred_conditions or "").split(",") if c],
            "verifiedDonorOnly": bool(self.verified_donor_only),
            "matchAlertsEnabled": bool(self.match_alerts_enabled),
        }


class ListingEmbedding(db.Model):
    """Metadata for FAISS-indexed listing embeddings (vectors live in the rebuildable index file)."""

    __tablename__ = "listing_embeddings"

    id = db.Column(db.String(64), primary_key=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, unique=True, index=True)
    embedding_model = db.Column(db.String(120), nullable=False, default="")
    embedding_version = db.Column(db.String(40), nullable=False, default="")
    dimension = db.Column(db.Integer, nullable=False, default=0)
    content_hash = db.Column(db.String(64), nullable=False, default="")
    indexed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_client(self):
        return {
            "id": self.id,
            "listingId": self.listing_id,
            "embeddingModel": self.embedding_model,
            "embeddingVersion": self.embedding_version,
            "dimension": self.dimension,
            "indexedAt": self.indexed_at.isoformat() if self.indexed_at else None,
        }


class AiAnalysis(db.Model):
    __tablename__ = "ai_analysis"

    id = db.Column(db.String(64), primary_key=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=True, index=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True, index=True)
    analysis_type = db.Column(db.String(48), nullable=False, default="IMAGE")  # IMAGE | DESCRIPTION
    detected_category = db.Column(db.String(120), nullable=False, default="")
    confidence_score = db.Column(db.Float, nullable=False, default=0.0)
    damage_observations = db.Column(db.Text, nullable=False, default="")
    generated_description = db.Column(db.Text, nullable=False, default="")
    draft_json = db.Column(db.Text, nullable=False, default="{}")
    model_name = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        import json

        try:
            draft = json.loads(self.draft_json or "{}")
        except ValueError:
            draft = {}
        return {
            "id": self.id,
            "listingId": self.listing_id,
            "userId": self.user_id,
            "analysisType": self.analysis_type,
            "detectedCategory": self.detected_category,
            "confidenceScore": self.confidence_score,
            "damageObservations": self.damage_observations,
            "generatedDescription": self.generated_description,
            "draft": draft,
            "modelName": self.model_name,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class FraudFlag(db.Model):
    __tablename__ = "fraud_flags"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=True, index=True)
    message_id = db.Column(db.String(64), db.ForeignKey("messages.id"), nullable=True, index=True)
    risk_score = db.Column(db.Float, nullable=False, default=0.0)
    detection_type = db.Column(db.String(64), nullable=False, index=True)  # DUPLICATE_IMAGE | SIMILAR_TEXT | SCAM_MESSAGE | ACCOUNT_PATTERN | ANOMALY
    evidence = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(32), nullable=False, default="OPEN", index=True)  # OPEN | REVIEWING | DISMISSED | ACTION_TAKEN
    review_notes = db.Column(db.Text, nullable=False, default="")
    reviewed_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    __table_args__ = (
        db.UniqueConstraint("detection_type", "user_id", "listing_id", "message_id", name="uq_fraud_signal"),
    )

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "listingId": self.listing_id,
            "messageId": self.message_id,
            "riskScore": self.risk_score,
            "detectionType": self.detection_type,
            "evidence": self.evidence,
            "status": self.status,
            "reviewNotes": self.review_notes,
            "reviewedBy": self.reviewed_by,
            "reviewedAt": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class SearchHistory(db.Model):
    __tablename__ = "search_history"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True, index=True)
    search_query = db.Column(db.String(500), nullable=False)
    language = db.Column(db.String(8), nullable=False, default="en")
    result_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "searchQuery": self.search_query,
            "language": self.language,
            "resultCount": self.result_count,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class DemandForecast(db.Model):
    __tablename__ = "demand_forecasts"

    id = db.Column(db.String(64), primary_key=True)
    category_id = db.Column(db.String(64), db.ForeignKey("categories.id"), nullable=True, index=True)
    city = db.Column(db.String(80), nullable=False, default="", index=True)
    state = db.Column(db.String(80), nullable=False, default="", index=True)
    forecast_period = db.Column(db.String(16), nullable=False)  # YYYY-MM
    predicted_demand = db.Column(db.Float, nullable=False, default=0.0)
    actual_demand = db.Column(db.Float, nullable=True)
    method = db.Column(db.String(48), nullable=False, default="baseline")  # baseline | xgboost
    model_version = db.Column(db.String(48), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    __table_args__ = (
        db.UniqueConstraint("category_id", "city", "state", "forecast_period", name="uq_forecast_cell"),
    )

    def to_client(self):
        return {
            "id": self.id,
            "categoryId": self.category_id,
            "city": self.city,
            "state": self.state,
            "forecastPeriod": self.forecast_period,
            "predictedDemand": self.predicted_demand,
            "actualDemand": self.actual_demand,
            "method": self.method,
            "modelVersion": self.model_version,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class UserFeedback(db.Model):
    __tablename__ = "user_feedback"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    recommendation_id = db.Column(db.String(64), nullable=False, index=True)  # listing id that was recommended
    feedback_type = db.Column(db.String(32), nullable=False)  # CLICK | REQUEST | COMPLETED | DISMISS
    match_score = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "userId": self.user_id,
            "recommendationId": self.recommendation_id,
            "feedbackType": self.feedback_type,
            "matchScore": self.match_score,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class ChatMessage(db.Model):
    """ArogyaX AI Assistant conversation history (user <-> assistant)."""

    __tablename__ = "ai_chat_messages"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True, index=True)
    session_id = db.Column(db.String(64), nullable=False, default="default", index=True)
    role = db.Column(db.String(16), nullable=False)  # user | assistant
    content = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(8), nullable=False, default="en")
    listing_ids = db.Column(db.String(400), nullable=False, default="")  # comma-separated cards shown
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "language": self.language,
            "listingIds": [x for x in (self.listing_ids or "").split(",") if x],
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
