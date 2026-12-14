from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from geoalchemy2 import WKTElement
from geoalchemy2.functions import ST_DWithin
from sqlalchemy import and_, func, literal_column, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    BoundingBox,
    CrisisEvent,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
)
from app.domain.repositories.interfaces import ICrisisEventRepository
from app.infrastructure.database.models.orm_models import EventModel

logger = get_logger(__name__)

SORTABLE_COLUMNS = {
    "occurred_at",
    "ingested_at",
    "updated_at",
    "title",
    "magnitude",
    "event_type",
    "source",
    "status",
    "country_code",
    "confidence_score",
}

UPSERT_BATCH_SIZE = 500


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _eager_options():
    return (
        selectinload(EventModel.severity_score),
        selectinload(EventModel.escalation_prediction),
        selectinload(EventModel.anomaly_detection),
        selectinload(EventModel.nlp_summary),
    )


def _point(location: GeoPoint) -> WKTElement:
    return WKTElement(f"POINT({location.longitude} {location.latitude})", srid=4326)


class CrisisEventRepository(ICrisisEventRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    def _orm_to_entity(self, model: EventModel) -> CrisisEvent:
        location = None
        if model.location is not None:
            from geoalchemy2.shape import to_shape

            shape = to_shape(model.location)
            location = GeoPoint(latitude=shape.y, longitude=shape.x)

        event = CrisisEvent(
            id=model.id,
            external_id=model.external_id,
            source=IngestionSource(model.source),
            event_type=EventType(model.event_type),
            status=EventStatus(model.status),
            title=model.title,
            description=model.description or "",
            location=location,
            location_name=model.location_name or "",
            country_code=model.country_code or "",
            region=model.region or "",
            magnitude=model.magnitude,
            magnitude_unit=model.magnitude_unit or "",
            affected_area_km2=model.affected_area_km2,
            affected_population=model.affected_population,
            casualty_count=model.casualty_count,
            displacement_count=model.displacement_count,
            confidence_score=model.confidence_score if model.confidence_score is not None else 1.0,
            raw_data=model.raw_data or {},
            source_url=model.source_url or "",
            tags=list(model.tags or []),
            cluster_id=model.cluster_id,
            occurred_at=model.occurred_at,
            ingested_at=model.ingested_at,
            updated_at=model.updated_at,
        )

        if model.severity_score:
            from app.infrastructure.database.repositories.mappers import map_severity_score_model

            event.severity_score = map_severity_score_model(model.severity_score)

        if model.escalation_prediction:
            from app.infrastructure.database.repositories.mappers import map_escalation_model

            event.escalation_prediction = map_escalation_model(model.escalation_prediction)

        if model.anomaly_detection:
            from app.infrastructure.database.repositories.mappers import map_anomaly_model

            event.anomaly_detection = map_anomaly_model(model.anomaly_detection)

        if model.nlp_summary:
            from app.infrastructure.database.repositories.mappers import map_nlp_summary_model

            event.nlp_summary = map_nlp_summary_model(model.nlp_summary)

        return event

    def _entity_to_orm_dict(self, event: CrisisEvent) -> dict[str, Any]:
        return {
            "id": event.id,
            "external_id": event.external_id,
            "source": event.source.value,
            "event_type": event.event_type.value,
            "status": event.status.value,
            "title": event.title,
            "description": event.description,
            "location": _point(event.location) if event.location else None,
            "location_name": event.location_name,
            "country_code": event.country_code,
            "region": event.region,
            "magnitude": event.magnitude,
            "magnitude_unit": event.magnitude_unit,
            "affected_area_km2": event.affected_area_km2,
            "affected_population": event.affected_population,
            "casualty_count": event.casualty_count,
            "displacement_count": event.displacement_count,
            "confidence_score": event.confidence_score,
            "raw_data": event.raw_data,
            "source_url": event.source_url,
            "tags": event.tags,
            "cluster_id": event.cluster_id,
            "occurred_at": _as_utc(event.occurred_at),
            "ingested_at": _as_utc(event.ingested_at),
            "updated_at": _as_utc(event.updated_at),
        }

    async def create(self, event: CrisisEvent) -> CrisisEvent:
        data = self._entity_to_orm_dict(event)
        model = EventModel(**data)
        self._session.add(model)
        await self._session.flush()
        created = await self.get_by_id(event.id)
        return created if created is not None else self._orm_to_entity(model)

    async def get_by_id(self, event_id: UUID) -> CrisisEvent | None:
        result = await self._session.execute(
            select(EventModel)
            .options(*_eager_options())
            .where(EventModel.id == event_id)
            .execution_options(populate_existing=True)
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return self._orm_to_entity(model)

    async def get_by_external_id(
        self, external_id: str, source: IngestionSource
    ) -> CrisisEvent | None:
        result = await self._session.execute(
            select(EventModel)
            .options(*_eager_options())
            .where(and_(EventModel.external_id == external_id, EventModel.source == source.value))
            .execution_options(populate_existing=True)
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return self._orm_to_entity(model)

    async def update(self, event: CrisisEvent) -> CrisisEvent:
        data = self._entity_to_orm_dict(event)
        update_data = {k: v for k, v in data.items() if k not in ("id", "location")}
        if event.location:
            update_data["location"] = _point(event.location)

        await self._session.execute(
            update(EventModel).where(EventModel.id == event.id).values(**update_data)
        )
        await self._session.flush()
        updated = await self.get_by_id(event.id)
        if updated is None:
            raise LookupError(f"Event {event.id} not found")
        return updated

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
    ) -> tuple[list[CrisisEvent], int]:
        from sqlalchemy.orm import joinedload

        from app.infrastructure.database.models.orm_models import SeverityScoreModel

        query = select(EventModel).options(
            joinedload(EventModel.severity_score),
            joinedload(EventModel.escalation_prediction),
            joinedload(EventModel.anomaly_detection),
            joinedload(EventModel.nlp_summary),
        )
        conditions = []

        if event_types:
            conditions.append(EventModel.event_type.in_([et.value for et in event_types]))
        if sources:
            conditions.append(EventModel.source.in_([s.value for s in sources]))
        if status:
            conditions.append(EventModel.status == status.value)
        if start_date:
            conditions.append(EventModel.occurred_at >= _as_utc(start_date))
        if end_date:
            conditions.append(EventModel.occurred_at <= _as_utc(end_date))
        if country_code:
            conditions.append(EventModel.country_code == country_code.upper())
        if search_query:
            pattern = f"%{search_query}%"
            conditions.append(
                or_(
                    EventModel.title.ilike(pattern),
                    EventModel.description.ilike(pattern),
                    EventModel.location_name.ilike(pattern),
                )
            )

        if bounding_box:
            bbox_wkt = (
                f"POLYGON(({bounding_box.min_longitude} {bounding_box.min_latitude}, "
                f"{bounding_box.max_longitude} {bounding_box.min_latitude}, "
                f"{bounding_box.max_longitude} {bounding_box.max_latitude}, "
                f"{bounding_box.min_longitude} {bounding_box.max_latitude}, "
                f"{bounding_box.min_longitude} {bounding_box.min_latitude}))"
            )
            from geoalchemy2.functions import ST_GeomFromText, ST_Intersects

            conditions.append(ST_Intersects(EventModel.location, ST_GeomFromText(bbox_wkt, 4326)))

        if conditions:
            query = query.where(and_(*conditions))

        if min_severity is not None or max_severity is not None:
            query = query.join(SeverityScoreModel, EventModel.id == SeverityScoreModel.event_id)
            if min_severity is not None:
                query = query.where(SeverityScoreModel.score >= min_severity)
            if max_severity is not None:
                query = query.where(SeverityScoreModel.score <= max_severity)

        count_result = await self._session.execute(
            select(func.count()).select_from(query.order_by(None).subquery())
        )
        total_count = count_result.scalar() or 0

        sort_key = sort_by if sort_by in SORTABLE_COLUMNS else "occurred_at"
        sort_column = getattr(EventModel, sort_key)
        query = query.order_by(
            sort_column.desc() if sort_desc else sort_column.asc(), EventModel.id.asc()
        )
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self._session.execute(query)
        models = result.unique().scalars().all()
        return [self._orm_to_entity(m) for m in models], total_count

    async def find_within_radius(
        self, center: GeoPoint, radius_km: float, event_type: EventType | None = None
    ) -> list[CrisisEvent]:
        radius_meters = radius_km * 1000

        query = (
            select(EventModel)
            .options(*_eager_options())
            .where(ST_DWithin(EventModel.location, _point(center), radius_meters))
        )
        if event_type:
            query = query.where(EventModel.event_type == event_type.value)

        result = await self._session.execute(query)
        return [self._orm_to_entity(m) for m in result.scalars().all()]

    async def find_similar_historical(
        self, event: CrisisEvent, limit: int = 10
    ) -> list[CrisisEvent]:
        query = (
            select(EventModel)
            .options(*_eager_options())
            .where(
                and_(
                    EventModel.event_type == event.event_type.value,
                    EventModel.id != event.id,
                    EventModel.occurred_at < _as_utc(event.occurred_at),
                )
            )
        )

        if event.location:
            query = query.order_by(
                func.ST_Distance(EventModel.location, _point(event.location)).asc(),
                EventModel.occurred_at.desc(),
            )
        else:
            query = query.order_by(EventModel.occurred_at.desc())

        result = await self._session.execute(query.limit(limit))
        return [self._orm_to_entity(m) for m in result.scalars().all()]

    async def get_event_counts_by_type(
        self, start_date: datetime, end_date: datetime
    ) -> dict[str, int]:
        result = await self._session.execute(
            select(EventModel.event_type, func.count(EventModel.id).label("count"))
            .where(
                and_(
                    EventModel.occurred_at >= _as_utc(start_date),
                    EventModel.occurred_at <= _as_utc(end_date),
                )
            )
            .group_by(EventModel.event_type)
        )
        return {row.event_type: row.count for row in result}

    async def get_time_series(
        self,
        event_type: EventType | None = None,
        interval: str = "1 day",
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[dict[str, Any]]:
        unit = interval.replace("1 ", "")
        if unit not in {"hour", "day", "week", "month"}:
            raise ValueError(f"Unsupported interval: {interval}")
        time_bucket = func.date_trunc(unit, EventModel.occurred_at).label("bucket")
        query = select(time_bucket, func.count(EventModel.id).label("count"))

        conditions = []
        if event_type:
            conditions.append(EventModel.event_type == event_type.value)
        if start_date:
            conditions.append(EventModel.occurred_at >= _as_utc(start_date))
        if end_date:
            conditions.append(EventModel.occurred_at <= _as_utc(end_date))
        if conditions:
            query = query.where(and_(*conditions))

        query = query.group_by("bucket").order_by("bucket")
        result = await self._session.execute(query)
        return [{"timestamp": row.bucket, "count": row.count} for row in result]

    async def bulk_upsert(self, events: list[CrisisEvent]) -> int:
        if not events:
            return 0

        unique: dict[tuple[str, str], CrisisEvent] = {}
        for event in events:
            unique[(event.external_id, event.source.value)] = event
        rows = [self._entity_to_orm_dict(event) for event in unique.values()]

        inserted = 0
        for start in range(0, len(rows), UPSERT_BATCH_SIZE):
            batch = rows[start : start + UPSERT_BATCH_SIZE]
            stmt = pg_insert(EventModel).values(batch)
            update_columns = {
                column: stmt.excluded[column]
                for column in batch[0]
                if column
                not in ("id", "external_id", "source", "ingested_at", "location", "cluster_id")
            }
            update_columns["location"] = func.coalesce(stmt.excluded.location, EventModel.location)
            stmt = stmt.on_conflict_do_update(
                constraint="uq_events_external_source", set_=update_columns
            ).returning(literal_column("(xmax = 0)").label("inserted"))
            result = await self._session.execute(stmt)
            inserted += sum(1 for row in result if row.inserted)
        await self._session.flush()
        return inserted

