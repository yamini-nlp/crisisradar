import uuid

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.sql import func


class Base(DeclarativeBase):
    pass


class EventModel(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("external_id", "source", name="uq_events_external_source"),
        Index("ix_events_occurred_at", "occurred_at"),
        Index("ix_events_event_type", "event_type"),
        Index("ix_events_source", "source"),
        Index("ix_events_status", "status"),
        Index("ix_events_country_code", "country_code"),
        Index("ix_events_location", "location", postgresql_using="gist"),
        {"postgresql_partition_by": "RANGE (occurred_at)"},
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id = Column(String(255), nullable=False)
    source = Column(String(50), nullable=False)
    event_type = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False, default="active")
    title = Column(Text, nullable=False)
    description = Column(Text, default="")
    location = Column(Geography(geometry_type="POINT", srid=4326), nullable=True)
    location_name = Column(String(500), default="")
    country_code = Column(String(10), default="")
    region = Column(String(255), default="")
    magnitude = Column(Float, nullable=True)
    magnitude_unit = Column(String(50), default="")
    affected_area_km2 = Column(Float, nullable=True)
    affected_population = Column(BigInteger, nullable=True)
    casualty_count = Column(Integer, nullable=True)
    displacement_count = Column(Integer, nullable=True)
    confidence_score = Column(Float, default=1.0)
    raw_data = Column(JSONB, default=dict)
    source_url = Column(Text, default="")
    tags = Column(ARRAY(String), default=list)
    cluster_id = Column(UUID(as_uuid=True), ForeignKey("crisis_clusters.id"), nullable=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    ingested_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now()
    )

    severity_score = relationship(
        "SeverityScoreModel", back_populates="event", uselist=False, lazy="select"
    )
    escalation_prediction = relationship(
        "EscalationPredictionModel", back_populates="event", uselist=False, lazy="select"
    )
    anomaly_detection = relationship(
        "AnomalyDetectionModel", back_populates="event", uselist=False, lazy="select"
    )
    nlp_summary = relationship(
        "NLPSummaryModel", back_populates="event", uselist=False, lazy="select"
    )
    cluster = relationship("CrisisClusterModel", back_populates="events", foreign_keys=[cluster_id])


class SeverityScoreModel(Base):
    __tablename__ = "severity_scores"
    __table_args__ = (
        Index("ix_severity_scores_event_id", "event_id"),
        Index("ix_severity_scores_score", "score"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    score = Column(Float, nullable=False)
    confidence_lower = Column(Float, nullable=False, default=0.0)
    confidence_upper = Column(Float, nullable=False, default=10.0)
    severity_level = Column(String(50), nullable=False)
    feature_contributions = Column(JSONB, default=dict)
    model_version = Column(String(50), default="1.0.0")
    explanation = Column(JSONB, default=dict)
    computed_at = Column(DateTime(timezone=True), nullable=False, default=func.now())

    event = relationship("EventModel", back_populates="severity_score")


class EscalationPredictionModel(Base):
    __tablename__ = "escalation_predictions"
    __table_args__ = (
        Index("ix_escalation_event_id", "event_id"),
        Index("ix_escalation_probability", "probability_7d"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    probability_7d = Column(Float, nullable=False)
    confidence = Column(Float, nullable=False)
    top_factors = Column(JSONB, default=list)
    shap_values = Column(JSONB, default=dict)
    model_version = Column(String(50), default="1.0.0")
    reasoning = Column(Text, default="")
    limitations = Column(ARRAY(String), default=list)
    predicted_at = Column(DateTime(timezone=True), nullable=False, default=func.now())

    event = relationship("EventModel", back_populates="escalation_prediction")


class AnomalyDetectionModel(Base):
    __tablename__ = "anomaly_detections"
    __table_args__ = (
        Index("ix_anomaly_event_id", "event_id"),
        Index("ix_anomaly_score", "anomaly_score"),
        Index("ix_anomaly_detected_at", "detected_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    anomaly_score = Column(Float, nullable=False)
    is_anomaly = Column(Boolean, default=False)
    anomaly_type = Column(String(100), default="")
    contributing_features = Column(JSONB, default=dict)
    description = Column(Text, default="")
    detected_at = Column(DateTime(timezone=True), nullable=False, default=func.now())

    event = relationship("EventModel", back_populates="anomaly_detection")


class CrisisClusterModel(Base):
    __tablename__ = "crisis_clusters"
    __table_args__ = (
        Index("ix_clusters_centroid", "centroid", postgresql_using="gist"),
        Index("ix_clusters_updated_at", "updated_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_label = Column(Integer, nullable=False)
    centroid = Column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    event_count = Column(Integer, default=0)
    radius_km = Column(Float, default=0.0)
    dominant_event_type = Column(String(50), nullable=False)
    average_severity = Column(Float, default=0.0)
    bounding_box = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now()
    )

    events = relationship(
        "EventModel", back_populates="cluster", foreign_keys=[EventModel.cluster_id]
    )


class AlertRuleModel(Base):
    __tablename__ = "alert_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    rule_type = Column(String(50), nullable=False, default="threshold")
    conditions = Column(JSONB, nullable=False, default=dict)
    notification_channels = Column(ARRAY(String), default=list)
    webhook_url = Column(Text, nullable=True)
    email_recipients = Column(ARRAY(String), default=list)
    slack_channel = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    cooldown_minutes = Column(Integer, default=60)
    created_by = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now()
    )

    alerts = relationship("AlertModel", back_populates="rule")


class AlertModel(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_triggered_at", "triggered_at"),
        Index("ix_alerts_delivery_status", "delivery_status"),
        Index("ix_alerts_acknowledged", "acknowledged"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id = Column(UUID(as_uuid=True), ForeignKey("alert_rules.id"), nullable=False)
    event_id = Column(UUID(as_uuid=True), ForeignKey("events.id"), nullable=True)
    cluster_id = Column(UUID(as_uuid=True), ForeignKey("crisis_clusters.id"), nullable=True)
    title = Column(String(500), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(50), nullable=False)
    triggered_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    delivery_status = Column(String(50), default="pending")
    delivery_attempts = Column(Integer, default=0)
    reasoning = Column(JSONB, default=dict)
    acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(String(255), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)

    rule = relationship("AlertRuleModel", back_populates="alerts")


class NLPSummaryModel(Base):
    __tablename__ = "nlp_summaries"
    __table_args__ = (Index("ix_nlp_event_id", "event_id"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary_text = Column(Text, default="")
    entities = Column(JSONB, default=list)
    keywords = Column(ARRAY(String), default=list)
    sentiment_score = Column(Float, default=0.0)
    sentiment_label = Column(String(50), default="neutral")
    detected_language = Column(String(10), default="en")
    processed_at = Column(DateTime(timezone=True), nullable=False, default=func.now())

    event = relationship("EventModel", back_populates="nlp_summary")


class ModelVersionModel(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        Index("ix_model_versions_name", "model_name"),
        Index("ix_model_versions_active", "is_active"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_name = Column(String(255), nullable=False)
    version = Column(String(50), nullable=False)
    model_type = Column(String(100), nullable=False)
    metrics = Column(JSONB, default=dict)
    feature_importance = Column(JSONB, default=dict)
    training_samples = Column(Integer, default=0)
    training_duration_seconds = Column(Float, default=0.0)
    is_active = Column(Boolean, default=False)
    artifact_path = Column(Text, default="")
    parameters = Column(JSONB, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    deployed_at = Column(DateTime(timezone=True), nullable=True)


class DataQualityMetricModel(Base):
    __tablename__ = "data_quality_metrics"
    __table_args__ = (
        Index("ix_dq_source", "source"),
        Index("ix_dq_measured_at", "measured_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)
    completeness_score = Column(Float, default=1.0)
    freshness_score = Column(Float, default=1.0)
    consistency_score = Column(Float, default=1.0)
    validity_score = Column(Float, default=1.0)
    overall_score = Column(Float, default=1.0)
    record_count = Column(Integer, default=0)
    null_rate = Column(Float, default=0.0)
    duplicate_rate = Column(Float, default=0.0)
    schema_drift_detected = Column(Boolean, default=False)
    details = Column(JSONB, default=dict)
    measured_at = Column(DateTime(timezone=True), nullable=False, default=func.now())


class SourceHealthModel(Base):
    __tablename__ = "source_health"
    __table_args__ = (UniqueConstraint("source", name="uq_source_health_source"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)
    is_healthy = Column(Boolean, default=True)
    last_successful_fetch = Column(DateTime(timezone=True), nullable=True)
    last_failed_fetch = Column(DateTime(timezone=True), nullable=True)
    consecutive_failures = Column(Integer, default=0)
    average_response_ms = Column(Float, default=0.0)
    events_ingested_24h = Column(Integer, default=0)
    circuit_breaker_open = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)
    checked_at = Column(DateTime(timezone=True), nullable=False, default=func.now())


class AuditLogModel(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_timestamp", "timestamp"),
        Index("ix_audit_logs_entity_type", "entity_type"),
        Index("ix_audit_logs_user_id", "user_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=True)
    action = Column(String(100), nullable=False)
    user_id = Column(String(255), nullable=True)
    ip_address = Column(String(50), nullable=True)
    changes = Column(JSONB, default=dict)
    extra_metadata = Column("metadata", JSONB, default=dict)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=func.now())


class IngestionJobModel(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = (
        Index("ix_ingestion_jobs_source", "source"),
        Index("ix_ingestion_jobs_started_at", "started_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source = Column(String(50), nullable=False)
    job_type = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False, default="running")
    records_fetched = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    records_updated = Column(Integer, default=0)
    records_skipped = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Float, nullable=True)
    extra_metadata = Column("metadata", JSONB, default=dict)
    