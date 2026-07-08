from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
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
    async def create(self, event: CrisisEvent) -> CrisisEvent: ...

    @abstractmethod
    async def get_by_id(self, event_id: UUID) -> CrisisEvent | None: ...

    @abstractmethod
    async def get_by_external_id(
        self, external_id: str, source: IngestionSource
    ) -> CrisisEvent | None: ...

    @abstractmethod
    async def update(self, event: CrisisEvent) -> CrisisEvent: ...

    @abstractmethod
    async def list_events(
        self,
        page: int = 1,
        page_size: int = 50,
        event_types: list[EventType] | None = None,
        sources: list[IngestionSource] | None = None,
        status: EventStatus | None = None,
        min_severity: float | None = None,
        max_severity: float | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        bounding_box: BoundingBox | None = None,
        country_code: str | None = None,
        search_query: str | None = None,
        sort_by: str = "occurred_at",
        sort_desc: bool = True,
    ) -> tuple[list[CrisisEvent], int]: ...

    @abstractmethod
    async def find_within_radius(
        self, center: GeoPoint, radius_km: float, event_type: EventType | None = None
    ) -> list[CrisisEvent]: ...

    @abstractmethod
    async def find_similar_historical(
        self, event: CrisisEvent, limit: int = 10
    ) -> list[CrisisEvent]: ...

    @abstractmethod
    async def get_event_counts_by_type(
        self, start_date: datetime, end_date: datetime
    ) -> dict[str, int]: ...

    @abstractmethod
    async def get_time_series(
        self,
        event_type: EventType | None = None,
        interval: str = "1 day",
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[dict[str, Any]]: ...

    @abstractmethod
    async def bulk_upsert(self, events: list[CrisisEvent]) -> int: ...


class ISeverityScoreRepository(ABC):
    @abstractmethod
    async def create(self, score: SeverityScore) -> SeverityScore: ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> SeverityScore | None: ...

    @abstractmethod
    async def get_latest_scores(self, limit: int = 100) -> list[SeverityScore]: ...

    @abstractmethod
    async def get_score_distribution(self) -> dict[str, int]: ...


class IEscalationPredictionRepository(ABC):
    @abstractmethod
    async def create(self, prediction: EscalationPrediction) -> EscalationPrediction: ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> EscalationPrediction | None: ...

    @abstractmethod
    async def get_high_risk_events(self, threshold: float = 0.7) -> list[EscalationPrediction]: ...


class IAnomalyDetectionRepository(ABC):
    @abstractmethod
    async def create(self, detection: AnomalyDetection) -> AnomalyDetection: ...

    @abstractmethod
    async def list_anomalies(
        self, page: int = 1, page_size: int = 50, start_date: datetime | None = None
    ) -> tuple[list[AnomalyDetection], int]: ...

    @abstractmethod
    async def get_anomaly_rate(self, days: int = 7) -> float: ...


class ICrisisClusterRepository(ABC):
    @abstractmethod
    async def upsert(self, cluster: CrisisCluster) -> CrisisCluster: ...

    @abstractmethod
    async def get_by_id(self, cluster_id: UUID) -> CrisisCluster | None: ...

    @abstractmethod
    async def list_active_clusters(self) -> list[CrisisCluster]: ...

    @abstractmethod
    async def find_clusters_in_bbox(self, bbox: BoundingBox) -> list[CrisisCluster]: ...

    @abstractmethod
    async def delete_stale_clusters(self, older_than: datetime) -> int: ...


class IAlertRepository(ABC):
    @abstractmethod
    async def create(self, alert: Alert) -> Alert: ...

    @abstractmethod
    async def get_by_id(self, alert_id: UUID) -> Alert | None: ...

    @abstractmethod
    async def list_alerts(
        self, page: int = 1, page_size: int = 50, acknowledged: bool | None = None
    ) -> tuple[list[Alert], int]: ...

    @abstractmethod
    async def mark_delivered(self, alert_id: UUID, delivery_status: str) -> None: ...

    @abstractmethod
    async def acknowledge(self, alert_id: UUID, acknowledged_by: str) -> None: ...

    @abstractmethod
    async def get_pending_deliveries(self) -> list[Alert]: ...


class IAlertRuleRepository(ABC):
    @abstractmethod
    async def create(self, rule: AlertRule) -> AlertRule: ...

    @abstractmethod
    async def get_by_id(self, rule_id: UUID) -> AlertRule | None: ...

    @abstractmethod
    async def list_active_rules(self) -> list[AlertRule]: ...

    @abstractmethod
    async def update(self, rule: AlertRule) -> AlertRule: ...

    @abstractmethod
    async def delete(self, rule_id: UUID) -> None: ...


class IModelVersionRepository(ABC):
    @abstractmethod
    async def create(self, model: ModelVersion) -> ModelVersion: ...

    @abstractmethod
    async def get_active_version(self, model_name: str) -> ModelVersion | None: ...

    @abstractmethod
    async def list_versions(self, model_name: str) -> list[ModelVersion]: ...

    @abstractmethod
    async def activate_version(self, model_id: UUID) -> None: ...


class IDataQualityRepository(ABC):
    @abstractmethod
    async def create(self, metric: DataQualityMetric) -> DataQualityMetric: ...

    @abstractmethod
    async def get_latest_by_source(self, source: IngestionSource) -> DataQualityMetric | None: ...

    @abstractmethod
    async def list_metrics(
        self, source: IngestionSource | None = None, limit: int = 100
    ) -> list[DataQualityMetric]: ...


class INLPSummaryRepository(ABC):
    @abstractmethod
    async def create(self, summary: NLPSummary) -> NLPSummary: ...

    @abstractmethod
    async def get_by_event_id(self, event_id: UUID) -> NLPSummary | None: ...

    @abstractmethod
    async def find_similar_by_embedding(
        self, embedding: list[float], limit: int = 10
    ) -> list[NLPSummary]: ...


class ISourceHealthRepository(ABC):
    @abstractmethod
    async def upsert(self, health: SourceHealth) -> SourceHealth: ...

    @abstractmethod
    async def get_by_source(self, source: IngestionSource) -> SourceHealth | None: ...

    @abstractmethod
    async def list_all(self) -> list[SourceHealth]: ...
