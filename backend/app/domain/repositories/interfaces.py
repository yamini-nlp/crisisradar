from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from app.domain.entities.crisis_event import (
    Alert,
    AlertRule,
    AnomalyDetection,
    BoundingBox,
    CrisisCluster,
    CrisisEvent,
    DataQualityMetric,
    EscalationPrediction,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
    ModelVersion,
    NLPSummary,
    SeverityScore,
    SourceHealth,
)


class ICrisisEventRepository(ABC):
    @abstractmethod
    async def create(self, event: CrisisEvent) -> CrisisEvent:
        ...

    @abstractmethod
    async def get_by_id(self, event_id: UUID) -> Optional[CrisisEvent]:
        ...

    @abstractmethod
    async def get_by_external_id(self, external_id: str, source: IngestionSource) -> Optional[CrisisEvent]:
        ...

    @abstractmethod
    async def update(self, event: CrisisEvent) -> CrisisEvent:
        ...

    @abstractmethod
    async def list_events(
        self,
        page: int = 1,
        page_size: int = 50,
        event_types: Optional[List[EventType]] = None,
        sources: Optional[List[IngestionSource]] = None,
        status: Optional[EventStatus] = None,
        min_severity: Optional[float] = None,
        max_severity: Optional[float] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        bounding_box: Optional[BoundingBox] = None,
        country_code: Optional[str] = None,
        search_query: Optional[str] = None,
        sort_by: str = "occurred_at",
        sort_desc: bool = True,
    ) -> Tuple[List[CrisisEvent], int]:
        ...

    @abstractmethod
    async def find_within_radius(
        self, center: GeoPoint, radius_km: float, event_type: Optional[EventType] = None
    ) -> List[CrisisEvent]:
        ...

    @abstractmethod
    async def find_similar_historical(
        self, event: CrisisEvent, limit: int = 10
    ) -> List[CrisisEvent]:
        ...

    @abstractmethod
    async def get_event_counts_by_type(
        self, start_date: datetime, end_date: datetime
    ) -> Dict[str, int]:
        ...

    @abstractmethod
    async def get_time_series(
        self,
        event_type: Optional[EventType] = None,
        interval: str = "1 day",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    async def bulk_upsert(self, events: List[CrisisEvent]) -> int:
        ...


class ISeverityScoreRepository(ABC):
    @abstractmethod
    async def create(self, score: SeverityScore) -> SeverityScore:
        ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> Optional[SeverityScore]:
        ...

    @abstractmethod
    async def get_latest_scores(self, limit: int = 100) -> List[SeverityScore]:
        ...

    @abstractmethod
    async def get_score_distribution(self) -> Dict[str, int]:
        ...


class IEscalationPredictionRepository(ABC):
    @abstractmethod
    async def create(self, prediction: EscalationPrediction) -> EscalationPrediction:
        ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> Optional[EscalationPrediction]:
        ...

    @abstractmethod
    async def get_high_risk_events(self, threshold: float = 0.7) -> List[EscalationPrediction]:
        ...


class IAnomalyDetectionRepository(ABC):
    @abstractmethod
    async def create(self, detection: AnomalyDetection) -> AnomalyDetection:
        ...

    @abstractmethod
    async def list_anomalies(
        self, page: int = 1, page_size: int = 50, start_date: Optional[datetime] = None
    ) -> Tuple[List[AnomalyDetection], int]:
        ...

    @abstractmethod
    async def get_anomaly_rate(self, days: int = 7) -> float:
        ...


class ICrisisClusterRepository(ABC):
    @abstractmethod
    async def upsert(self, cluster: CrisisCluster) -> CrisisCluster:
        ...

    @abstractmethod
    async def get_by_id(self, cluster_id: UUID) -> Optional[CrisisCluster]:
        ...

    @abstractmethod
    async def list_active_clusters(self) -> List[CrisisCluster]:
        ...

    @abstractmethod
    async def find_clusters_in_bbox(self, bbox: BoundingBox) -> List[CrisisCluster]:
        ...

    @abstractmethod
    async def delete_stale_clusters(self, older_than: datetime) -> int:
        ...


class IAlertRepository(ABC):
    @abstractmethod
    async def create(self, alert: Alert) -> Alert:
        ...

    @abstractmethod
    async def get_by_id(self, alert_id: UUID) -> Optional[Alert]:
        ...

    @abstractmethod
    async def list_alerts(
        self, page: int = 1, page_size: int = 50, acknowledged: Optional[bool] = None
    ) -> Tuple[List[Alert], int]:
        ...

    @abstractmethod
    async def mark_delivered(self, alert_id: UUID, delivery_status: str) -> None:
        ...

    @abstractmethod
    async def acknowledge(self, alert_id: UUID, acknowledged_by: str) -> None:
        ...

    @abstractmethod
    async def get_pending_deliveries(self) -> List[Alert]:
        ...


class IAlertRuleRepository(ABC):
    @abstractmethod
    async def create(self, rule: AlertRule) -> AlertRule:
        ...

    @abstractmethod
    async def get_by_id(self, rule_id: UUID) -> Optional[AlertRule]:
        ...

    @abstractmethod
    async def list_active_rules(self) -> List[AlertRule]:
        ...

    @abstractmethod
    async def update(self, rule: AlertRule) -> AlertRule:
        ...

    @abstractmethod
    async def delete(self, rule_id: UUID) -> None:
        ...


class IModelVersionRepository(ABC):
    @abstractmethod
    async def create(self, model: ModelVersion) -> ModelVersion:
        ...

    @abstractmethod
    async def get_active_version(self, model_name: str) -> Optional[ModelVersion]:
        ...

    @abstractmethod
    async def list_versions(self, model_name: str) -> List[ModelVersion]:
        ...

    @abstractmethod
    async def activate_version(self, model_id: UUID) -> None:
        ...


class IDataQualityRepository(ABC):
    @abstractmethod
    async def create(self, metric: DataQualityMetric) -> DataQualityMetric:
        ...

    @abstractmethod
    async def get_latest_by_source(self, source: IngestionSource) -> Optional[DataQualityMetric]:
        ...

    @abstractmethod
    async def list_metrics(
        self, source: Optional[IngestionSource] = None, limit: int = 100
    ) -> List[DataQualityMetric]:
        ...


class INLPSummaryRepository(ABC):
    @abstractmethod
    async def create(self, summary: NLPSummary) -> NLPSummary:
        ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> Optional[NLPSummary]:
        ...

    @abstractmethod
    async def find_similar_by_embedding(
        self, embedding: List[float], limit: int = 10
    ) -> List[NLPSummary]:
        ...


class ISourceHealthRepository(ABC):
    @abstractmethod
    async def upsert(self, health: SourceHealth) -> SourceHealth:
        ...

    @abstractmethod
    async def get_by_source(self, source: IngestionSource) -> Optional[SourceHealth]:
        ...

    @abstractmethod
    async def list_all(self) -> List[SourceHealth]:
        ...
