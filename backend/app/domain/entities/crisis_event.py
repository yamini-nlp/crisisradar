from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4


class EventType(str, Enum):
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


class EventStatus(str, Enum):
    ACTIVE = "active"
    MONITORING = "monitoring"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MINIMAL = "minimal"


class IngestionSource(str, Enum):
    USGS = "usgs"
    NASA_EONET = "nasa_eonet"
    RELIEFWEB = "reliefweb"
    TWITTER = "twitter"
    MANUAL = "manual"


@dataclass
class GeoPoint:
    latitude: float
    longitude: float
    altitude_meters: Optional[float] = None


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
    feature_contributions: Dict[str, float] = field(default_factory=dict)
    model_version: str = "1.0.0"
    computed_at: datetime = field(default_factory=datetime.utcnow)
    explanation: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EscalationPrediction:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    probability_7d: float = 0.0
    confidence: float = 0.0
    top_factors: List[Dict[str, Any]] = field(default_factory=list)
    shap_values: Dict[str, float] = field(default_factory=dict)
    model_version: str = "1.0.0"
    predicted_at: datetime = field(default_factory=datetime.utcnow)
    reasoning: str = ""
    limitations: List[str] = field(default_factory=list)


@dataclass
class AnomalyDetection:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    anomaly_score: float = 0.0
    is_anomaly: bool = False
    anomaly_type: str = ""
    contributing_features: Dict[str, float] = field(default_factory=dict)
    detected_at: datetime = field(default_factory=datetime.utcnow)
    description: str = ""


@dataclass
class CrisisCluster:
    id: UUID = field(default_factory=uuid4)
    cluster_label: int = 0
    centroid: GeoPoint = field(default_factory=lambda: GeoPoint(0.0, 0.0))
    event_ids: List[UUID] = field(default_factory=list)
    event_count: int = 0
    radius_km: float = 0.0
    dominant_event_type: EventType = EventType.UNKNOWN
    average_severity: float = 0.0
    bounding_box: Optional[BoundingBox] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class NLPSummary:
    id: UUID = field(default_factory=uuid4)
    event_id: UUID = field(default_factory=uuid4)
    summary_text: str = ""
    entities: List[Dict[str, Any]] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    sentiment_score: float = 0.0
    sentiment_label: str = "neutral"
    detected_language: str = "en"
    embedding_vector: List[float] = field(default_factory=list)
    processed_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class DataQualityMetric:
    id: UUID = field(default_factory=uuid4)
    source: IngestionSource = IngestionSource.USGS
    completeness_score: float = 1.0
    freshness_score: float = 1.0
    consistency_score: float = 1.0
    validity_score: float = 1.0
    overall_score: float = 1.0
    record_count: int = 0
    null_rate: float = 0.0
    duplicate_rate: float = 0.0
    schema_drift_detected: bool = False
    measured_at: datetime = field(default_factory=datetime.utcnow)
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CrisisEvent:
    id: UUID = field(default_factory=uuid4)
    external_id: str = ""
    source: IngestionSource = IngestionSource.USGS
    event_type: EventType = EventType.UNKNOWN
    status: EventStatus = EventStatus.ACTIVE
    title: str = ""
    description: str = ""
    location: Optional[GeoPoint] = None
    location_name: str = ""
    country_code: str = ""
    region: str = ""
    magnitude: Optional[float] = None
    magnitude_unit: str = ""
    affected_area_km2: Optional[float] = None
    affected_population: Optional[int] = None
    casualty_count: Optional[int] = None
    displacement_count: Optional[int] = None
    confidence_score: float = 1.0
    raw_data: Dict[str, Any] = field(default_factory=dict)
    source_url: str = ""
    occurred_at: datetime = field(default_factory=datetime.utcnow)
    ingested_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    severity_score: Optional[SeverityScore] = None
    escalation_prediction: Optional[EscalationPrediction] = None
    anomaly_detection: Optional[AnomalyDetection] = None
    nlp_summary: Optional[NLPSummary] = None
    tags: List[str] = field(default_factory=list)
    cluster_id: Optional[UUID] = None


@dataclass
class AlertRule:
    id: UUID = field(default_factory=uuid4)
    name: str = ""
    description: str = ""
    rule_type: str = "threshold"
    conditions: Dict[str, Any] = field(default_factory=dict)
    notification_channels: List[str] = field(default_factory=list)
    webhook_url: Optional[str] = None
    email_recipients: List[str] = field(default_factory=list)
    slack_channel: Optional[str] = None
    is_active: bool = True
    cooldown_minutes: int = 60
    created_by: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Alert:
    id: UUID = field(default_factory=uuid4)
    rule_id: UUID = field(default_factory=uuid4)
    event_id: Optional[UUID] = None
    cluster_id: Optional[UUID] = None
    title: str = ""
    message: str = ""
    severity: SeverityLevel = SeverityLevel.LOW
    triggered_at: datetime = field(default_factory=datetime.utcnow)
    delivered_at: Optional[datetime] = None
    delivery_status: str = "pending"
    delivery_attempts: int = 0
    reasoning: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None


@dataclass
class ModelVersion:
    id: UUID = field(default_factory=uuid4)
    model_name: str = ""
    version: str = ""
    model_type: str = ""
    metrics: Dict[str, float] = field(default_factory=dict)
    feature_importance: Dict[str, float] = field(default_factory=dict)
    training_samples: int = 0
    training_duration_seconds: float = 0.0
    is_active: bool = False
    artifact_path: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    deployed_at: Optional[datetime] = None
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SourceHealth:
    id: UUID = field(default_factory=uuid4)
    source: IngestionSource = IngestionSource.USGS
    is_healthy: bool = True
    last_successful_fetch: Optional[datetime] = None
    last_failed_fetch: Optional[datetime] = None
    consecutive_failures: int = 0
    average_response_ms: float = 0.0
    events_ingested_24h: int = 0
    circuit_breaker_open: bool = False
    checked_at: datetime = field(default_factory=datetime.utcnow)
    error_message: Optional[str] = None
