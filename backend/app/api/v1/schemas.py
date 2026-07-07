from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventTypeEnum(str, Enum):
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


class EventStatusEnum(str, Enum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class SeverityLevelEnum(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"


class IngestionSourceEnum(str, Enum):
    USGS = "usgs"
    NASA_EONET = "nasa_eonet"
    RELIEFWEB = "reliefweb"
    TWITTER = "twitter"
    MANUAL = "manual"


class GeoPointSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    altitude_meters: Optional[float] = None


class SeverityScoreSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    score: float = Field(ge=0.0, le=10.0)
    confidence_lower: float
    confidence_upper: float
    severity_level: SeverityLevelEnum
    feature_contributions: Dict[str, float] = Field(default_factory=dict)
    model_version: str
    computed_at: datetime
    explanation: Dict[str, Any] = Field(default_factory=dict)


class EscalationPredictionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    probability_7d: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    top_factors: List[Dict[str, Any]] = Field(default_factory=list)
    shap_values: Dict[str, float] = Field(default_factory=dict)
    model_version: str
    predicted_at: datetime
    reasoning: str
    limitations: List[str] = Field(default_factory=list)


class AnomalyDetectionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    anomaly_score: float
    is_anomaly: bool
    anomaly_type: str
    contributing_features: Dict[str, float] = Field(default_factory=dict)
    detected_at: datetime
    description: str


class NLPSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    summary_text: str
    entities: List[Dict[str, Any]] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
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
    location: Optional[GeoPointSchema] = None
    location_name: str
    country_code: str
    region: str
    magnitude: Optional[float] = None
    magnitude_unit: str
    affected_population: Optional[int] = None
    casualty_count: Optional[int] = None
    confidence_score: float
    source_url: str
    occurred_at: datetime
    ingested_at: datetime
    severity_score: Optional[SeverityScoreSchema] = None
    tags: List[str] = Field(default_factory=list)
    cluster_id: Optional[UUID] = None


class CrisisEventDetailSchema(CrisisEventListItemSchema):
    description: str
    affected_area_km2: Optional[float] = None
    displacement_count: Optional[int] = None
    raw_data: Dict[str, Any] = Field(default_factory=dict)
    escalation_prediction: Optional[EscalationPredictionSchema] = None
    anomaly_detection: Optional[AnomalyDetectionSchema] = None
    nlp_summary: Optional[NLPSummarySchema] = None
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
    bounding_box: Optional[Dict[str, float]] = None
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
    contributing_features: Dict[str, float] = Field(default_factory=dict)


class AlertSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rule_id: UUID
    event_id: Optional[UUID] = None
    cluster_id: Optional[UUID] = None
    title: str
    message: str
    severity: SeverityLevelEnum
    triggered_at: datetime
    delivered_at: Optional[datetime] = None
    delivery_status: str
    acknowledged: bool
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    reasoning: Dict[str, Any] = Field(default_factory=dict)


class AlertRuleCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="")
    rule_type: str = Field(default="threshold")
    conditions: Dict[str, Any] = Field(default_factory=dict)
    notification_channels: List[str] = Field(default_factory=list)
    webhook_url: Optional[str] = None
    email_recipients: List[str] = Field(default_factory=list)
    slack_channel: Optional[str] = None
    cooldown_minutes: int = Field(default=60, ge=1, le=10080)


class AlertRuleSchema(AlertRuleCreateSchema):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class ModelVersionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_name: str
    version: str
    model_type: str
    metrics: Dict[str, float] = Field(default_factory=dict)
    feature_importance: Dict[str, float] = Field(default_factory=dict)
    training_samples: int
    training_duration_seconds: float
    is_active: bool
    created_at: datetime
    deployed_at: Optional[datetime] = None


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
    details: Dict[str, Any] = Field(default_factory=dict)


class SourceHealthSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: IngestionSourceEnum
    is_healthy: bool
    last_successful_fetch: Optional[datetime] = None
    last_failed_fetch: Optional[datetime] = None
    consecutive_failures: int
    average_response_ms: float
    events_ingested_24h: int
    circuit_breaker_open: bool
    checked_at: datetime
    error_message: Optional[str] = None


class PaginatedResponse(BaseModel):
    items: List[Any]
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
    events_by_type: Dict[str, int]
    events_by_source: Dict[str, int]
    top_affected_countries: List[Dict[str, Any]]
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
    average_severity: Optional[float] = None
    event_type: Optional[str] = None


class TrendAnalysisSchema(BaseModel):
    interval: str
    event_type: Optional[str] = None
    start_date: datetime
    end_date: datetime
    series: List[TimeSeriesPointSchema]
    total_events: int
    trend_direction: str
    trend_percentage_change: float
    anomaly_periods: List[datetime] = Field(default_factory=list)


class EventFilterSchema(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
    event_types: Optional[List[EventTypeEnum]] = None
    sources: Optional[List[IngestionSourceEnum]] = None
    status: Optional[EventStatusEnum] = None
    min_severity: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    max_severity: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    country_code: Optional[str] = None
    search_query: Optional[str] = None
    sort_by: str = "occurred_at"
    sort_desc: bool = True
    min_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    max_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    min_longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    max_longitude: Optional[float] = Field(default=None, ge=-180, le=180)
