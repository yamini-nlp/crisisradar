import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.schemas import (
    CrisisEventDetailSchema,
    CrisisEventListItemSchema,
    EscalationPredictionSchema,
    EventFilterSchema,
    EventStatusEnum,
    PaginatedResponse,
)
from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    BoundingBox as DomainBBox,
    EventStatus,
    EventType,
    IngestionSource,
)
from app.infrastructure.database.repositories.crisis_event_repository import CrisisEventRepository
from app.infrastructure.database.session import get_db
from app.ml.models.escalation_engine import EscalationForecastingEngine
from app.ml.models.severity_engine import SeverityScoringEngine

router = APIRouter(prefix="/events", tags=["Events"])
logger = get_logger(__name__)

_severity_engine = SeverityScoringEngine()
_escalation_engine = EscalationForecastingEngine()


def _parse_datetime(value: str | None, name: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid {name} format")
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _domain_bbox(filters: EventFilterSchema) -> DomainBBox | None:
    if all(
        v is not None
        for v in [
            filters.min_latitude,
            filters.max_latitude,
            filters.min_longitude,
            filters.max_longitude,
        ]
    ):
        return DomainBBox(
            min_latitude=filters.min_latitude,
            min_longitude=filters.min_longitude,
            max_latitude=filters.max_latitude,
            max_longitude=filters.max_longitude,
        )
    return None


@router.get("", response_model=PaginatedResponse, summary="List crisis events")
async def list_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    event_types: str | None = Query(None, description="Comma-separated event types"),
    sources: str | None = Query(None, description="Comma-separated sources"),
    status: EventStatusEnum | None = Query(None),
    min_severity: float | None = Query(None, ge=0.0, le=10.0),
    max_severity: float | None = Query(None, ge=0.0, le=10.0),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    country_code: str | None = Query(None),
    search_query: str | None = Query(None),
    sort_by: str = Query("occurred_at"),
    sort_desc: bool = Query(True),
    min_lat: float | None = Query(None, ge=-90, le=90),
    max_lat: float | None = Query(None, ge=-90, le=90),
    min_lon: float | None = Query(None, ge=-180, le=180),
    max_lon: float | None = Query(None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
):
    try:
        parsed_event_types = (
            [EventType(et.strip()) for et in event_types.split(",") if et.strip()]
            if event_types
            else None
        )
        parsed_sources = (
            [IngestionSource(src.strip()) for src in sources.split(",") if src.strip()]
            if sources
            else None
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    parsed_status = EventStatus(status.value) if status else None
    parsed_start = _parse_datetime(start_date, "start_date")
    parsed_end = _parse_datetime(end_date, "end_date")

    bbox = None
    if all(v is not None for v in [min_lat, max_lat, min_lon, max_lon]):
        bbox = DomainBBox(
            min_latitude=min_lat,
            min_longitude=min_lon,
            max_latitude=max_lat,
            max_longitude=max_lon,
        )

    repo = CrisisEventRepository(db)
    events, total = await repo.list_events(
        page=page,
        page_size=page_size,
        event_types=parsed_event_types,
        sources=parsed_sources,
        status=parsed_status,
        min_severity=min_severity,
        max_severity=max_severity,
        start_date=parsed_start,
        end_date=parsed_end,
        bounding_box=bbox,
        country_code=country_code,
        search_query=search_query,
        sort_by=sort_by,
        sort_desc=sort_desc,
    )

    items = []
    for event in events:
        item = _event_to_list_schema(event)
        items.append(item)

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 1,
    )


@router.get("/{event_id}", response_model=CrisisEventDetailSchema, summary="Get event details")
async def get_event(event_id: UUID, db: AsyncSession = Depends(get_db)):
    repo = CrisisEventRepository(db)
    event = await repo.get_by_id(event_id)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    return _event_to_detail_schema(event)


@router.get(
    "/{event_id}/predictions",
    response_model=EscalationPredictionSchema,
    summary="Get escalation prediction",
)
async def get_event_predictions(event_id: UUID, db: AsyncSession = Depends(get_db)):
    repo = CrisisEventRepository(db)
    event = await repo.get_by_id(event_id)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")

    if event.escalation_prediction:
        pred = event.escalation_prediction
        return EscalationPredictionSchema(
            id=pred.id,
            probability_7d=pred.probability_7d,
            confidence=pred.confidence,
            top_factors=pred.top_factors,
            shap_values=pred.shap_values,
            model_version=pred.model_version,
            predicted_at=pred.predicted_at,
            reasoning=pred.reasoning,
            limitations=pred.limitations,
        )

    if event.severity_score is None:
        event.severity_score = await _severity_engine.compute_severity(event)

    prediction = await _escalation_engine.predict(event)
    return EscalationPredictionSchema(
        id=prediction.id,
        probability_7d=prediction.probability_7d,
        confidence=prediction.confidence,
        top_factors=prediction.top_factors,
        shap_values=prediction.shap_values,
        model_version=prediction.model_version,
        predicted_at=prediction.predicted_at,
        reasoning=prediction.reasoning,
        limitations=prediction.limitations,
    )


@router.get(
    "/{event_id}/similar",
    response_model=list[CrisisEventListItemSchema],
    summary="Get similar historical events",
)
async def get_similar_events(
    event_id: UUID, limit: int = Query(10, ge=1, le=50), db: AsyncSession = Depends(get_db)
):
    repo = CrisisEventRepository(db)
    event = await repo.get_by_id(event_id)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    similar = await repo.find_similar_historical(event, limit=limit)
    return [_event_to_list_schema(e) for e in similar]


def _event_to_list_schema(event) -> dict[str, Any]:
    location = None
    if event.location:
        location = {"latitude": event.location.latitude, "longitude": event.location.longitude}

    severity = None
    if event.severity_score:
        s = event.severity_score
        severity = {
            "id": str(s.id),
            "score": s.score,
            "confidence_lower": s.confidence_lower,
            "confidence_upper": s.confidence_upper,
            "severity_level": s.severity_level.value,
            "feature_contributions": s.feature_contributions,
            "model_version": s.model_version,
            "computed_at": s.computed_at.isoformat(),
            "explanation": s.explanation,
        }

    return {
        "id": str(event.id),
        "external_id": event.external_id,
        "source": event.source.value,
        "event_type": event.event_type.value,
        "status": event.status.value,
        "title": event.title,
        "location": location,
        "location_name": event.location_name,
        "country_code": event.country_code,
        "region": event.region,
        "magnitude": event.magnitude,
        "magnitude_unit": event.magnitude_unit,
        "affected_population": event.affected_population,
        "casualty_count": event.casualty_count,
        "confidence_score": event.confidence_score,
        "source_url": event.source_url,
        "occurred_at": event.occurred_at.isoformat(),
        "ingested_at": event.ingested_at.isoformat(),
        "severity_score": severity,
        "tags": event.tags,
        "cluster_id": str(event.cluster_id) if event.cluster_id else None,
    }


def _event_to_detail_schema(event) -> dict[str, Any]:
    base = _event_to_list_schema(event)
    base["description"] = event.description
    base["affected_area_km2"] = event.affected_area_km2
    base["displacement_count"] = event.displacement_count
    base["raw_data"] = event.raw_data
    base["updated_at"] = event.updated_at.isoformat()

    if event.escalation_prediction:
        ep = event.escalation_prediction
        base["escalation_prediction"] = {
            "id": str(ep.id),
            "probability_7d": ep.probability_7d,
            "confidence": ep.confidence,
            "top_factors": ep.top_factors,
            "shap_values": ep.shap_values,
            "model_version": ep.model_version,
            "predicted_at": ep.predicted_at.isoformat(),
            "reasoning": ep.reasoning,
            "limitations": ep.limitations,
        }
    else:
        base["escalation_prediction"] = None

    if event.anomaly_detection:
        ad = event.anomaly_detection
        base["anomaly_detection"] = {
            "id": str(ad.id),
            "anomaly_score": ad.anomaly_score,
            "is_anomaly": ad.is_anomaly,
            "anomaly_type": ad.anomaly_type,
            "contributing_features": ad.contributing_features,
            "detected_at": ad.detected_at.isoformat(),
            "description": ad.description,
        }
    else:
        base["anomaly_detection"] = None

    if event.nlp_summary:
        ns = event.nlp_summary
        base["nlp_summary"] = {
            "id": str(ns.id),
            "summary_text": ns.summary_text,
            "entities": ns.entities,
            "keywords": ns.keywords,
            "sentiment_score": ns.sentiment_score,
            "sentiment_label": ns.sentiment_label,
            "detected_language": ns.detected_language,
            "processed_at": ns.processed_at.isoformat(),
        }
    else:
        base["nlp_summary"] = None

    return base