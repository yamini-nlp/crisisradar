from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EventTypeEnum(StrEnum):
    EARTHQUAKE = "earthquake"
    WILDFIRE = "wildfire"
    FLOOD = "flood"
    HURRICANE = "hurricane"
    TORNADO = "tornado"
    TSUNAMI = "tsunami"
    VOLCANIC = "volcanic"
    DROUGHT = "drought"
    LANDSLIDE = "landslide"
    CONFLICT = "conflict"
    EPIDEMIC = "epidemic"
    INDUSTRIAL = "industrial"
    UNKNOWN = "unknown"


class EventStatusEnum(StrEnum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class SeverityLevelEnum(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"


class IngestionSourceEnum(StrEnum):
    USGS = "usgs"
    NASA_EONET = "nasa_eonet"
    RELIEFWEB = "reliefweb"
    TWITTER = "twitter"
    MANUAL = "manual"


class GeoPointSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    altitude_meters: float | None = None


class SeverityScoreSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    score: float = Field(ge=0.0, le=10.0)
    confidence_lower: float
    confidence_upper: float
    severity_level: SeverityLevelEnum
    feature_contributions: dict[str, float] = Field(default_factory=dict)
    model_version: str
    computed_at: datetime
    explanation: dict[str, Any] = Field(default_factory=dict)


class EscalationPredictionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    probability_7d: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    top_factors: list[dict[str, Any]] = Field(default_factory=list)
    shap_values: dict[str, float] = Field(default_factory=dict)
    model_version: str
    predicted_at: datetime
    reasoning: str
    limitations: list[str] = Field(default_factory=list)


class AnomalyDetectionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    anomaly_score: float
    is_anomaly: bool
    anomaly_type: str
    contributing_features: dict[str, float] = Field(default_factory=dict)
    detected_at: datetime
    description: str


class NLPSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    summary_text: str
    entities: list[dict[str, Any]] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    sentiment_score: float
    sentiment_label: str
    detected_language: str
    processed_at: datetime


class CrisisEventListItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    external_id: str
    source: IngestionSourceEnum
    event_type: EventTypeEnum
    status: EventStatusEnum
    title: str
    location: GeoPointSchema | None = None
    location_name: str
    country_code: str
    region: str
    magnitude: float | None = None
    magnitude_unit: str
    affected_population: int | None = None
    casualty_count: int | None = None
    confidence_score: float
    source_url: str
    occurred_at: datetime
    ingested_at: datetime
    severity_score: SeverityScoreSchema | None = None
    tags: list[str] = Field(default_factory=list)
    cluster_id: UUID | None = None


class CrisisEventDetailSchema(CrisisEventListItemSchema):
    description: str
    affected_area_km2: float | None = None
    displacement_count: int | None = None
    raw_data: dict[str, Any] = Field(default_factory=dict)
    escalation_prediction: EscalationPredictionSchema | None = None
    anomaly_detection: AnomalyDetectionSchema | None = None
    nlp_summary: NLPSummarySchema | None = None
    updated_at: datetime


class CrisisClusterSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    cluster_label: int
    centroid: GeoPointSchema
    event_count: int
    radius_km: float
    dominant_event_type: EventTypeEnum
    average_severity: float
    bounding_box: dict[str, float] | None = None
    created_at: datetime
    updated_at: datetime


class AnomalyListItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_id: UUID
    anomaly_score: float
    is_anomaly: bool
    anomaly_type: str
    description: str
    detected_at: datetime
    contributing_features: dict[str, float] = Field(default_factory=dict)


class AlertSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rule_id: UUID
    event_id: UUID | None = None
    cluster_id: UUID | None = None
    title: str
    message: str
    severity: SeverityLevelEnum
    triggered_at: datetime
    delivered_at: datetime | None = None
    delivery_status: str
    acknowledged: bool
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None
    reasoning: dict[str, Any] = Field(default_factory=dict)


class AlertRuleCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="")
    rule_type: str = Field(default="threshold")
    conditions: dict[str, Any] = Field(default_factory=dict)
    notification_channels: list[str] = Field(default_factory=list)
    webhook_url: str | None = None
    email_recipients: list[str] = Field(default_factory=list)
    slack_channel: str | None = None
    cooldown_minutes: int = Field(default=60, ge=1, le=10080)


class AlertRuleSchema(AlertRuleCreateSchema):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class ModelVersionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: UUID
    model_name: str
    version: str
    model_type: str
    metrics: dict[str, float] = Field(default_factory=dict)
    feature_importance: dict[str, float] = Field(default_factory=dict)
    training_samples: int
    training_duration_seconds: float
    is_active: bool
    created_at: datetime
    deployed_at: datetime | None = None


class DataQualitySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source: IngestionSourceEnum
    completeness_score: float
    freshness_score: float
    consistency_score: float
    validity_score: float
    overall_score: float
    record_count: int
    null_rate: float
    duplicate_rate: float
    schema_drift_detected: bool
    measured_at: datetime
    details: dict[str, Any] = Field(default_factory=dict)


class SourceHealthSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: IngestionSourceEnum
    is_healthy: bool
    last_successful_fetch: datetime | None = None
    last_failed_fetch: datetime | None = None
    consecutive_failures: int
    average_response_ms: float
    events_ingested_24h: int
    circuit_breaker_open: bool
    checked_at: datetime
    error_message: str | None = None


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


class EventStatsSchema(BaseModel):
    total_events: int
    active_events: int
    events_last_24h: int
    events_last_7d: int
    average_severity: float
    critical_events: int
    events_by_type: dict[str, int]
    events_by_source: dict[str, int]
    top_affected_countries: list[dict[str, Any]]
    anomaly_rate: float
    high_escalation_count: int


class LoginRequestSchema(BaseModel):
    username: str
    password: str


class TokenResponseSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TimeSeriesPointSchema(BaseModel):
    timestamp: datetime
    count: int
    average_severity: float | None = None
    event_type: str | None = None


class TrendAnalysisSchema(BaseModel):
    interval: str
    event_type: str | None = None
    start_date: datetime
    end_date: datetime
    series: list[TimeSeriesPointSchema]
    total_events: int
    trend_direction: str
    trend_percentage_change: float
    anomaly_periods: list[datetime] = Field(default_factory=list)


class EventFilterSchema(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
    event_types: list[EventTypeEnum] | None = None
    sources: list[IngestionSourceEnum] | None = None
    status: EventStatusEnum | None = None
    min_severity: float | None = Field(default=None, ge=0.0, le=10.0)
    max_severity: float | None = Field(default=None, ge=0.0, le=10.0)
    start_date: datetime | None = None
    end_date: datetime | None = None
    country_code: str | None = None
    search_query: str | None = None
    sort_by: str = "occurred_at"
    sort_desc: bool = True
    min_latitude: float | None = Field(default=None, ge=-90, le=90)
    max_latitude: float | None = Field(default=None, ge=-90, le=90)
    min_longitude: float | None = Field(default=None, ge=-180, le=180)
    max_longitude: float | None = Field(default=None, ge=-180, le=180)
