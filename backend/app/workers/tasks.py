import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.logging import get_logger
from app.domain.entities.crisis_event import CrisisEvent
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def run_async(coro):
    from app.infrastructure.database.session import dispose_engine

    async def _runner():
        try:
            return await coro
        finally:
            await dispose_engine()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_runner())
    finally:
        loop.close()
        asyncio.set_event_loop(None)


async def _ingest_source(
    source: str,
    job_type: str,
    fetch: Callable[[], Awaitable[list[CrisisEvent]]],
) -> dict[str, Any]:
    from sqlalchemy import func, select

    from app.infrastructure.database.models.orm_models import (
        EventModel,
        IngestionJobModel,
        SourceHealthModel,
    )
    from app.infrastructure.database.repositories.crisis_event_repository import (
        CrisisEventRepository,
    )
    from app.infrastructure.database.session import get_db_session

    start_time = datetime.now(UTC)
    job_id = uuid.uuid4()

    async with get_db_session() as db:
        db.add(
            IngestionJobModel(
                id=job_id,
                source=source,
                job_type=job_type,
                status="running",
                started_at=start_time,
            )
        )

    try:
        fetch_started = datetime.now(UTC)
        events = await fetch()
        response_ms = (datetime.now(UTC) - fetch_started).total_seconds() * 1000

        async with get_db_session() as db:
            repo = CrisisEventRepository(db)
            inserted = await repo.bulk_upsert(events)

            result = await db.execute(
                select(SourceHealthModel).where(SourceHealthModel.source == source)
            )
            health = result.scalar_one_or_none()
            if not health:
                health = SourceHealthModel(source=source)
                db.add(health)
            now = datetime.now(UTC)
            ingested_result = await db.execute(
                select(func.count(EventModel.id)).where(
                    EventModel.source == source,
                    EventModel.ingested_at >= now - timedelta(hours=24),
                )
            )
            health.events_ingested_24h = ingested_result.scalar() or 0
            health.is_healthy = True
            health.last_successful_fetch = now
            health.consecutive_failures = 0
            health.average_response_ms = response_ms
            health.circuit_breaker_open = False
            health.error_message = None
            health.checked_at = now

        async with get_db_session() as db:
            result = await db.execute(
                select(IngestionJobModel).where(IngestionJobModel.id == job_id)
            )
            job = result.scalar_one()
            job.status = "completed"
            job.records_fetched = len(events)
            job.records_inserted = inserted
            job.records_updated = len(events) - inserted
            job.completed_at = datetime.now(UTC)
            job.duration_seconds = (job.completed_at - start_time).total_seconds()

        logger.info(f"{source}_ingestion_complete", fetched=len(events), inserted=inserted)
        return {"source": source, "fetched": len(events), "inserted": inserted}

    except Exception as exc:
        async with get_db_session() as db:
            result = await db.execute(
                select(IngestionJobModel).where(IngestionJobModel.id == job_id)
            )
            job = result.scalar_one_or_none()
            if job:
                job.status = "failed"
                job.error_message = str(exc)
                job.completed_at = datetime.now(UTC)

            result2 = await db.execute(
                select(SourceHealthModel).where(SourceHealthModel.source == source)
            )
            health = result2.scalar_one_or_none()
            if not health:
                health = SourceHealthModel(source=source)
                db.add(health)
            now = datetime.now(UTC)
            health.is_healthy = False
            health.last_failed_fetch = now
            health.consecutive_failures = (health.consecutive_failures or 0) + 1
            health.error_message = str(exc)
            health.circuit_breaker_open = "circuit breaker is open" in str(exc)
            health.checked_at = now

        logger.error(f"{source}_ingestion_failed", error=str(exc))
        raise


@celery_app.task(
    name="app.workers.tasks.ingest_usgs",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def ingest_usgs(self):
    return run_async(_ingest_usgs_async())


async def _ingest_usgs_async() -> dict[str, Any]:
    from app.infrastructure.external.clients.usgs_client import USGSClient

    async def fetch() -> list[CrisisEvent]:
        since = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)
        async with USGSClient() as client:
            return await client.fetch_recent_earthquakes(start_time=since)

    return await _ingest_source("usgs", "fetch_earthquakes", fetch)


@celery_app.task(
    name="app.workers.tasks.ingest_nasa_eonet",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def ingest_nasa_eonet(self):
    return run_async(_ingest_nasa_async())


async def _ingest_nasa_async() -> dict[str, Any]:
    from app.infrastructure.external.clients.nasa_eonet_client import NASAEONETClient

    async def fetch() -> list[CrisisEvent]:
        async with NASAEONETClient() as client:
            return await client.fetch_active_events(days=1)

    return await _ingest_source("nasa_eonet", "fetch_active_events", fetch)


@celery_app.task(
    name="app.workers.tasks.ingest_reliefweb",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def ingest_reliefweb(self):
    return run_async(_ingest_reliefweb_async())


async def _ingest_reliefweb_async() -> dict[str, Any]:
    from app.infrastructure.external.clients.reliefweb_client import ReliefWebClient

    async def fetch() -> list[CrisisEvent]:
        async with ReliefWebClient() as client:
            return await client.fetch_disasters(limit=100)

    return await _ingest_source("reliefweb", "fetch_disasters", fetch)


@celery_app.task(name="app.workers.tasks.score_events", bind=True, max_retries=2)
def score_events(self):
    return run_async(_score_events_async())


async def _score_events_async() -> dict[str, Any]:
    from sqlalchemy import or_, select
    from sqlalchemy.orm import joinedload

    from app.infrastructure.database.models.orm_models import (
        AnomalyDetectionModel,
        EscalationPredictionModel,
        EventModel,
        SeverityScoreModel,
    )
    from app.infrastructure.database.repositories.crisis_event_repository import (
        CrisisEventRepository,
    )
    from app.infrastructure.database.session import get_db_session
    from app.ml.models.anomaly_engine import AnomalyDetectionEngine
    from app.ml.models.escalation_engine import EscalationForecastingEngine
    from app.ml.models.severity_engine import SeverityScoringEngine

    severity_engine = SeverityScoringEngine()
    escalation_engine = EscalationForecastingEngine()
    anomaly_engine = AnomalyDetectionEngine()

    async with get_db_session() as db:
        result = await db.execute(
            select(EventModel)
            .options(
                joinedload(EventModel.severity_score),
                joinedload(EventModel.escalation_prediction),
                joinedload(EventModel.anomaly_detection),
                joinedload(EventModel.nlp_summary),
            )
            .outerjoin(SeverityScoreModel, EventModel.id == SeverityScoreModel.event_id)
            .outerjoin(
                EscalationPredictionModel, EventModel.id == EscalationPredictionModel.event_id
            )
            .outerjoin(AnomalyDetectionModel, EventModel.id == AnomalyDetectionModel.event_id)
            .where(
                or_(
                    SeverityScoreModel.id.is_(None),
                    EscalationPredictionModel.id.is_(None),
                    AnomalyDetectionModel.id.is_(None),
                )
            )
            .order_by(EventModel.occurred_at.desc())
            .limit(200)
        )
        pending_models = result.unique().scalars().all()

        if not pending_models:
            return {"scored": 0}

        repo = CrisisEventRepository(db)
        pending = [repo._orm_to_entity(m) for m in pending_models]

    scored = 0
    for event in pending:
        try:
            new_rows: list[Any] = []

            if event.severity_score is None:
                score = await severity_engine.compute_severity(event)
                event.severity_score = score
                new_rows.append(
                    SeverityScoreModel(
                        event_id=event.id,
                        score=score.score,
                        confidence_lower=score.confidence_lower,
                        confidence_upper=score.confidence_upper,
                        severity_level=score.severity_level.value,
                        feature_contributions=score.feature_contributions,
                        model_version=score.model_version,
                        explanation=score.explanation,
                    )
                )

            if event.escalation_prediction is None:
                prediction = await escalation_engine.predict(event)
                new_rows.append(
                    EscalationPredictionModel(
                        event_id=event.id,
                        probability_7d=prediction.probability_7d,
                        confidence=prediction.confidence,
                        top_factors=prediction.top_factors,
                        shap_values=prediction.shap_values,
                        model_version=prediction.model_version,
                        reasoning=prediction.reasoning,
                        limitations=prediction.limitations,
                    )
                )

            if event.anomaly_detection is None:
                anomaly = await anomaly_engine.detect(event)
                new_rows.append(
                    AnomalyDetectionModel(
                        event_id=event.id,
                        anomaly_score=anomaly.anomaly_score,
                        is_anomaly=anomaly.is_anomaly,
                        anomaly_type=anomaly.anomaly_type,
                        contributing_features=anomaly.contributing_features,
                        description=anomaly.description,
                    )
                )

            async with get_db_session() as db:
                db.add_all(new_rows)
            scored += 1
        except Exception as exc:
            logger.error("score_event_failed", event_id=str(event.id), error=str(exc))

    logger.info("scoring_complete", scored=scored)
    return {"scored": scored}


@celery_app.task(name="app.workers.tasks.cluster_events", bind=True, max_retries=2)
def cluster_events(self):
    return run_async(_cluster_events_async())


async def _cluster_events_async() -> dict[str, Any]:
    from geoalchemy2 import WKTElement
    from sqlalchemy import delete, select, update
    from sqlalchemy.orm import joinedload

    from app.domain.services.clustering_service import GeospatialClusteringService
    from app.infrastructure.database.models.orm_models import (
        AlertModel,
        CrisisClusterModel,
        EventModel,
    )
    from app.infrastructure.database.repositories.crisis_event_repository import (
        CrisisEventRepository,
    )
    from app.infrastructure.database.session import get_db_session

    service = GeospatialClusteringService()
    since = datetime.now(UTC) - timedelta(days=7)

    async with get_db_session() as db:
        result = await db.execute(
            select(EventModel)
            .options(
                joinedload(EventModel.severity_score),
                joinedload(EventModel.escalation_prediction),
                joinedload(EventModel.anomaly_detection),
                joinedload(EventModel.nlp_summary),
            )
            .where(EventModel.occurred_at >= since)
            .where(EventModel.location.is_not(None))
            .limit(5000)
        )
        raw_events = result.unique().scalars().all()
        repo = CrisisEventRepository(db)
        events = [repo._orm_to_entity(e) for e in raw_events]

    clusters = service.cluster_events(events)

    async with get_db_session() as db:
        await db.execute(update(EventModel).values(cluster_id=None))
        await db.execute(update(AlertModel).values(cluster_id=None))
        await db.execute(delete(CrisisClusterModel))

        for cluster in clusters:
            db.add(
                CrisisClusterModel(
                    id=cluster.id,
                    cluster_label=cluster.cluster_label,
                    centroid=WKTElement(
                        f"POINT({cluster.centroid.longitude} {cluster.centroid.latitude})",
                        srid=4326,
                    ),
                    event_count=cluster.event_count,
                    radius_km=cluster.radius_km,
                    dominant_event_type=cluster.dominant_event_type.value,
                    average_severity=cluster.average_severity,
                    bounding_box={
                        "min_latitude": cluster.bounding_box.min_latitude,
                        "min_longitude": cluster.bounding_box.min_longitude,
                        "max_latitude": cluster.bounding_box.max_latitude,
                        "max_longitude": cluster.bounding_box.max_longitude,
                    }
                    if cluster.bounding_box
                    else None,
                )
            )
        await db.flush()

        for cluster in clusters:
            if cluster.event_ids:
                await db.execute(
                    update(EventModel)
                    .where(EventModel.id.in_(cluster.event_ids))
                    .values(cluster_id=cluster.id)
                )

    logger.info("clustering_complete", clusters=len(clusters))
    return {"clusters_created": len(clusters)}


@celery_app.task(name="app.workers.tasks.check_alert_rules", bind=True, max_retries=2)
def check_alert_rules(self):
    return run_async(_check_alert_rules_async())


async def _check_alert_rules_async() -> dict[str, Any]:
    from sqlalchemy import and_, select

    from app.infrastructure.database.models.orm_models import (
        AlertModel,
        AlertRuleModel,
        EventModel,
        SeverityScoreModel,
    )
    from app.infrastructure.database.session import get_db_session

    fired = 0
    async with get_db_session() as db:
        rules_result = await db.execute(select(AlertRuleModel).where(AlertRuleModel.is_active))
        rules = rules_result.scalars().all()

        for rule in rules:
            conditions = rule.conditions or {}
            min_severity = float(conditions.get("min_severity", 7.0))
            event_types = conditions.get("event_types", [])

            query = (
                select(EventModel, SeverityScoreModel)
                .join(SeverityScoreModel, EventModel.id == SeverityScoreModel.event_id)
                .where(SeverityScoreModel.score >= min_severity)
                .where(EventModel.status == "active")
                .order_by(EventModel.occurred_at.desc())
                .limit(5)
            )
            if event_types:
                query = query.where(EventModel.event_type.in_(event_types))

            result = await db.execute(query)
            matching = result.all()

            for event_row, score_row in matching:
                existing = await db.execute(
                    select(AlertModel.id).where(
                        and_(
                            AlertModel.rule_id == rule.id,
                            AlertModel.event_id == event_row.id,
                        )
                    )
                )
                if existing.first() is not None:
                    continue

                db.add(
                    AlertModel(
                        id=uuid.uuid4(),
                        rule_id=rule.id,
                        event_id=event_row.id,
                        title=f"High Severity Alert: {event_row.title[:100]}",
                        message=(
                            f"Event '{event_row.title}' has reached severity score "
                            f"{score_row.score:.1f}/10 ({score_row.severity_level}). "
                            f"Location: {event_row.location_name or 'Unknown'}."
                        ),
                        severity=score_row.severity_level,
                        delivery_status="pending",
                        reasoning={
                            "rule_name": rule.name,
                            "triggered_by": "severity_threshold",
                            "severity_score": score_row.score,
                            "threshold": min_severity,
                        },
                    )
                )
                fired += 1

            await db.flush()

    logger.info("alert_rules_checked", alerts_fired=fired)
    return {"alerts_fired": fired}


@celery_app.task(name="app.workers.tasks.compute_data_quality", bind=True)
def compute_data_quality(self):
    return run_async(_compute_data_quality_async())


async def _compute_data_quality_async() -> dict[str, Any]:
    from sqlalchemy import and_, func, or_, select

    from app.infrastructure.database.models.orm_models import DataQualityMetricModel, EventModel
    from app.infrastructure.database.session import get_db_session

    sources = ["usgs", "nasa_eonet", "reliefweb"]
    day_ago = datetime.now(UTC) - timedelta(hours=24)
    evaluated = 0

    async with get_db_session() as db:
        for source in sources:
            total_result = await db.execute(
                select(func.count(EventModel.id)).where(EventModel.source == source)
            )
            total = total_result.scalar() or 0
            if total == 0:
                continue

            recent_result = await db.execute(
                select(func.count(EventModel.id)).where(
                    and_(EventModel.source == source, EventModel.ingested_at >= day_ago)
                )
            )
            recent_count = recent_result.scalar() or 0

            no_location_result = await db.execute(
                select(func.count(EventModel.id)).where(
                    and_(EventModel.source == source, EventModel.location.is_(None))
                )
            )
            no_location = no_location_result.scalar() or 0

            invalid_result = await db.execute(
                select(func.count(EventModel.id)).where(
                    and_(
                        EventModel.source == source,
                        or_(
                            EventModel.title == "",
                            EventModel.magnitude < 0,
                            EventModel.magnitude > 10,
                        ),
                    )
                )
            )
            invalid = invalid_result.scalar() or 0

            future_result = await db.execute(
                select(func.count(EventModel.id)).where(
                    and_(
                        EventModel.source == source,
                        EventModel.occurred_at > EventModel.ingested_at + timedelta(days=1),
                    )
                )
            )
            future_dated = future_result.scalar() or 0

            distinct_result = await db.execute(
                select(
                    func.count(
                        func.distinct(
                            func.concat(
                                EventModel.title,
                                "|",
                                func.date_trunc("hour", EventModel.occurred_at),
                                "|",
                                EventModel.country_code,
                            )
                        )
                    )
                ).where(EventModel.source == source)
            )
            distinct_count = distinct_result.scalar() or 0

            completeness = max(0.0, 1.0 - (no_location / total) * 0.5)
            freshness = min(1.0, recent_count / max(total * 0.01, 1))
            consistency = max(0.0, 1.0 - future_dated / total)
            validity = max(0.0, 1.0 - invalid / total)
            duplicate_rate = max(0.0, (total - distinct_count) / total)
            overall = (completeness + freshness + consistency + validity) / 4.0

            db.add(
                DataQualityMetricModel(
                    id=uuid.uuid4(),
                    source=source,
                    completeness_score=round(completeness, 4),
                    freshness_score=round(freshness, 4),
                    consistency_score=round(consistency, 4),
                    validity_score=round(validity, 4),
                    overall_score=round(overall, 4),
                    record_count=total,
                    null_rate=round(no_location / total, 4),
                    duplicate_rate=round(duplicate_rate, 4),
                    schema_drift_detected=False,
                    details={
                        "recent_24h": recent_count,
                        "missing_location": no_location,
                        "invalid_records": invalid,
                        "future_dated": future_dated,
                    },
                )
            )
            evaluated += 1

        await db.flush()

    logger.info("data_quality_computed")
    return {"sources_evaluated": evaluated}
