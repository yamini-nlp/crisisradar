from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4


class EventType(StrEnum):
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


class EventStatus(StrEnum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class SeverityLevel(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"


class IngestionSource(StrEnum):
    USGS = "usgs"
    NASA_EONET = "nasa_eonet"
    RELIEFWEB = "reliefweb"
    TWITTER = "twitter"
    MANUAL = "manual"


@dataclass
class GeoPoint:
    latitude: float
    longitude: float
    altitude_meters: float | None = None


@dataclass
class BoundingBox:
    min_latitude: float
    min_longitude: float
    max_latitude: float
    max_longitude: float


@dataclass
class SeverityScore:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    score: float = 0.0
    confidence_lower: float = 0.0
    confidence_upper: float = 0.0
    severity_level: SeverityLevel = SeverityLevel.LOW
    feature_contributions: dict[str, float] = field(default_factory=dict)
    model_version: str = "1.0.0"
    computed_at: datetime = field(default_factory=datetime.utcnow)
    explanation: dict[str, Any] = field(default_factory=dict)


@dataclass
class EscalationPrediction:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    probability_7d: float = 0.0
    confidence: float = 0.0
    top_factors: list[dict[str, Any]] = field(default_factory=list)
    shap_values: dict[str, float] = field(default_factory=dict)
    model_version: str = "1.0.0"
    predicted_at: datetime = field(default_factory=datetime.utcnow)
    reasoning: str = ""
    limitations: list[str] = field(default_factory=list)


@dataclass
class AnomalyDetection:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    anomaly_score: float = 0.0
    is_anomaly: bool = False
    anomaly_type: str = ""
    contributing_features: dict[str, float] = field(default_factory=dict)
    detected_at: datetime = field(default_factory=datetime.utcnow)
    description: str = ""


@dataclass
class CrisisCluster:
    id: UUID = field(default_factory=uuid4)
    cluster_label: int = 0
    centroid: GeoPoint = field(default_factory=lambda: GeoPoint(0.0, 0.0))
    event_ids: list[UUID] = field(default_factory=list)
    event_count: int = 0
    radius_km: float = 0.0
    dominant_event_type: EventType = EventType.UNKNOWN
    average_severity: float = 0.0
    bounding_box: BoundingBox | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class NLPSummary:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    summary_text: str = ""
    entities: list[dict[str, Any]] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    sentiment_score: float = 0.0
    sentiment_label: str = "neutral"
    detected_language: str = "en"
    embedding_vector: list[float] = field(default_factory=list)
    processed_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class CrisisEvent:
    id: UUID = field(default_factory=uuid4)
    external_id: str = ""
    source: IngestionSource = IngestionSource.USGS
    event_type: EventType = EventType.UNKNOWN
    status: EventStatus = EventStatus.ACTIVE
    title: str = ""
    description: str = ""
    location: GeoPoint | None = None
    location_name: str = ""
    country_code: str = ""
    region: str = ""
    magnitude: float | None = None
    magnitude_unit: str = ""
    affected_area_km2: float | None = None
    affected_population: int | None = None
    casualty_count: int | None = None
    displacement_count: int | None = None
    confidence_score: float = 1.0
    raw_data: dict[str, Any] = field(default_factory=dict)
    source_url: str = ""
    occurred_at: datetime = field(default_factory=datetime.utcnow)
    ingested_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    severity_score: SeverityScore | None = None
    escalation_prediction: EscalationPrediction | None = None
    anomaly_detection: AnomalyDetection | None = None
    nlp_summary: NLPSummary | None = None
    tags: list[str] = field(default_factory=list)
    cluster_id: UUID | None = None
