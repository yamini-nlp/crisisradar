from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.entities.crisis_event import (
    BoundingBox,
    CrisisEvent,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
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
