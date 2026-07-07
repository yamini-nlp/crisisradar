from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from geoalchemy2.functions import ST_AsGeoJSON, ST_DWithin, ST_MakePoint, ST_SetSRID
from sqlalchemy import and_, cast, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    BoundingBox,
    CrisisEvent,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
    SeverityLevel,
    SeverityScore,
)
from app.domain.repositories.interfaces import ICrisisEventRepository
from app.infrastructure.database.models.orm_models import EventModel

logger = get_logger(__name__)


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
            confidence_score=model.confidence_score or 1.0,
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

    def _entity_to_orm_dict(self, event: CrisisEvent) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "id": event.id,
            "external_id": event.external_id,
            "source": event.source.value,
            "event_type": event.event_type.value,
            "status": event.status.value,
            "title": event.title,
            "description": event.description,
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
            "occurred_at": event.occurred_at,
            "ingested_at": event.ingested_at,
            "updated_at": event.updated_at,
        }
        if event.location:
            data["location"] = ST_SetSRID(
                ST_MakePoint(event.location.longitude, event.location.latitude), 4326
            )
        return data

    async def create(self, event: CrisisEvent) -> CrisisEvent:
        data = self._entity_to_orm_dict(event)
        model = EventModel(**{k: v for k, v in data.items() if k != "location"})
        if event.location:
            from geoalchemy2 import WKTElement
            model.location = WKTElement(
                f"POINT({event.location.longitude} {event.location.latitude})", srid=4326
            )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return self._orm_to_entity(model)

    async def get_by_id(self, event_id: UUID) -> Optional[CrisisEvent]:
        result = await self._session.execute(
            select(EventModel).where(EventModel.id == event_id)
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return self._orm_to_entity(model)

    async def get_by_external_id(self, external_id: str, source: IngestionSource) -> Optional[CrisisEvent]:
        result = await self._session.execute(
            select(EventModel).where(
                and_(EventModel.external_id == external_id, EventModel.source == source.value)
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return self._orm_to_entity(model)

    async def update(self, event: CrisisEvent) -> CrisisEvent:
        data = self._entity_to_orm_dict(event)
        location_val = None
        if event.location:
            from geoalchemy2 import WKTElement
            location_val = WKTElement(
                f"POINT({event.location.longitude} {event.location.latitude})", srid=4326
            )
        update_data = {k: v for k, v in data.items() if k not in ("id", "location")}
        if location_val is not None:
            update_data["location"] = location_val

        await self._session.execute(
            update(EventModel).where(EventModel.id == event.id).values(**update_data)
        )
        await self._session.flush()
        return await self.get_by_id(event.id)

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
        from app.infrastructure.database.models.orm_models import SeverityScoreModel
        from sqlalchemy.orm import joinedload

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
            conditions.append(EventModel.occurred_at >= start_date)
        if end_date:
            conditions.append(EventModel.occurred_at <= end_date)
        if country_code:
            conditions.append(EventModel.country_code == country_code.upper())
        if search_query:
            search_filter = or_(
                EventModel.title.ilike(f"%{search_query}%"),
                EventModel.description.ilike(f"%{search_query}%"),
                EventModel.location_name.ilike(f"%{search_query}%"),
            )
            conditions.append(search_filter)

        if bounding_box:
            bbox_wkt = (
                f"POLYGON(({bounding_box.min_longitude} {bounding_box.min_latitude}, "
                f"{bounding_box.max_longitude} {bounding_box.min_latitude}, "
                f"{bounding_box.max_longitude} {bounding_box.max_latitude}, "
                f"{bounding_box.min_longitude} {bounding_box.max_latitude}, "
                f"{bounding_box.min_longitude} {bounding_box.min_latitude}))"
            )
            from geoalchemy2.functions import ST_Intersects, ST_GeomFromText
            conditions.append(
                ST_Intersects(EventModel.location, ST_SetSRID(ST_GeomFromText(bbox_wkt), 4326))
            )

        if conditions:
            query = query.where(and_(*conditions))

        if min_severity is not None or max_severity is not None:
            query = query.join(SeverityScoreModel, EventModel.id == SeverityScoreModel.event_id)
            if min_severity is not None:
                query = query.where(SeverityScoreModel.score >= min_severity)
            if max_severity is not None:
                query = query.where(SeverityScoreModel.score <= max_severity)

        count_result = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        total_count = count_result.scalar() or 0

        sort_column = getattr(EventModel, sort_by, EventModel.occurred_at)
        query = query.order_by(sort_column.desc() if sort_desc else sort_column.asc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self._session.execute(query)
        models = result.unique().scalars().all()
        return [self._orm_to_entity(m) for m in models], total_count

    async def find_within_radius(
        self, center: GeoPoint, radius_km: float, event_type: Optional[EventType] = None
    ) -> List[CrisisEvent]:
        from geoalchemy2 import WKTElement
        center_point = WKTElement(f"POINT({center.longitude} {center.latitude})", srid=4326)
        radius_meters = radius_km * 1000

        query = select(EventModel).where(
            ST_DWithin(EventModel.location, center_point, radius_meters)
        )
        if event_type:
            query = query.where(EventModel.event_type == event_type.value)

        result = await self._session.execute(query)
        return [self._orm_to_entity(m) for m in result.scalars().all()]

    async def find_similar_historical(self, event: CrisisEvent, limit: int = 10) -> List[CrisisEvent]:
        query = select(EventModel).where(
            and_(
                EventModel.event_type == event.event_type.value,
                EventModel.id != event.id,
                EventModel.occurred_at < event.occurred_at,
            )
        ).order_by(EventModel.occurred_at.desc()).limit(limit)

        if event.location:
            from geoalchemy2 import WKTElement
            center = WKTElement(f"POINT({event.location.longitude} {event.location.latitude})", srid=4326)
            query = query.order_by(func.ST_Distance(EventModel.location, center))

        result = await self._session.execute(query)
        return [self._orm_to_entity(m) for m in result.scalars().all()]

    async def get_event_counts_by_type(self, start_date: datetime, end_date: datetime) -> Dict[str, int]:
        result = await self._session.execute(
            select(EventModel.event_type, func.count(EventModel.id).label("count"))
            .where(and_(EventModel.occurred_at >= start_date, EventModel.occurred_at <= end_date))
            .group_by(EventModel.event_type)
        )
        return {row.event_type: row.count for row in result}

    async def get_time_series(
        self,
        event_type: Optional[EventType] = None,
        interval: str = "1 day",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        time_bucket = func.date_trunc(interval.replace("1 ", ""), EventModel.occurred_at).label("bucket")
        query = select(time_bucket, func.count(EventModel.id).label("count"))

        conditions = []
        if event_type:
            conditions.append(EventModel.event_type == event_type.value)
        if start_date:
            conditions.append(EventModel.occurred_at >= start_date)
        if end_date:
            conditions.append(EventModel.occurred_at <= end_date)
        if conditions:
            query = query.where(and_(*conditions))

        query = query.group_by("bucket").order_by("bucket")
        result = await self._session.execute(query)
        return [{"timestamp": row.bucket, "count": row.count} for row in result]

    async def bulk_upsert(self, events: List[CrisisEvent]) -> int:
        if not events:
            return 0

        inserted = 0
        for event in events:
            existing = await self.get_by_external_id(event.external_id, event.source)
            if existing is None:
                await self.create(event)
                inserted += 1
            else:
                event.id = existing.id
                event.ingested_at = existing.ingested_at
                await self.update(event)
        return inserted
