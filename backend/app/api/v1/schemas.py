from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class AlertRuleCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    rule_type: Literal["threshold"] = "threshold"
    conditions: dict[str, Any] = Field(default_factory=dict)
    notification_channels: list[Literal["email", "webhook", "slack"]] = Field(default_factory=list)
    webhook_url: str | None = None
    email_recipients: list[str] = Field(default_factory=list)
    slack_channel: str | None = None
    cooldown_minutes: int = Field(default=60, ge=1, le=10080)

    @field_validator("conditions")
    @classmethod
    def _validate_conditions(cls, value: dict[str, Any]) -> dict[str, Any]:
        if "min_severity" in value:
            threshold = value["min_severity"]
            if isinstance(threshold, bool) or not isinstance(threshold, int | float):
                raise ValueError("min_severity must be a number")
            if not 0.0 <= float(threshold) <= 10.0:
                raise ValueError("min_severity must be between 0 and 10")
        if "event_types" in value:
            types = value["event_types"]
            valid = {member.value for member in EventTypeEnum}
            if not isinstance(types, list) or any(t not in valid for t in types):
                raise ValueError("event_types must be a list of known event types")
        return value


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
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class TokenResponseSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    role: str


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
