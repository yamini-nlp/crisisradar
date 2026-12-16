from app.domain.entities.crisis_event import (
    AnomalyDetection,
    EscalationPrediction,
    NLPSummary,
    SeverityLevel,
    SeverityScore,
)
from app.infrastructure.database.models.orm_models import (
    AnomalyDetectionModel,
    EscalationPredictionModel,
    NLPSummaryModel,
    SeverityScoreModel,
)


def map_severity_score_model(model: SeverityScoreModel) -> SeverityScore:
    return SeverityScore(
        id=model.id,
        event_id=model.event_id,
        score=model.score,
        confidence_lower=model.confidence_lower,
        confidence_upper=model.confidence_upper,
        severity_level=SeverityLevel(model.severity_level),
        feature_contributions=model.feature_contributions or {},
        model_version=model.model_version or "1.0.0",
        computed_at=model.computed_at,
        explanation=model.explanation or {},
    )


def map_escalation_model(model: EscalationPredictionModel) -> EscalationPrediction:
    return EscalationPrediction(
        id=model.id,
        event_id=model.event_id,
        probability_7d=model.probability_7d,
        confidence=model.confidence,
        top_factors=model.top_factors or [],
        shap_values=model.shap_values or {},
        model_version=model.model_version or "1.0.0",
        predicted_at=model.predicted_at,
        reasoning=model.reasoning or "",
        limitations=list(model.limitations or []),
    )


def map_anomaly_model(model: AnomalyDetectionModel) -> AnomalyDetection:
    return AnomalyDetection(
        id=model.id,
        event_id=model.event_id,
        anomaly_score=model.anomaly_score,
        is_anomaly=model.is_anomaly,
        anomaly_type=model.anomaly_type or "",
        contributing_features=model.contributing_features or {},
        detected_at=model.detected_at,
        description=model.description or "",
    )


def map_nlp_summary_model(model: NLPSummaryModel) -> NLPSummary:
    return NLPSummary(
        id=model.id,
        event_id=model.event_id,
        summary_text=model.summary_text or "",
        entities=model.entities or [],
        keywords=list(model.keywords or []),
        sentiment_score=model.sentiment_score or 0.0,
        sentiment_label=model.sentiment_label or "neutral",
        detected_language=model.detected_language or "en",
        processed_at=model.processed_at,
    )
