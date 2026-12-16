import asyncio
import contextlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.config import settings
from app.core.logging import get_logger
from app.infrastructure.database.models.orm_models import (
    AlertModel,
    AnomalyDetectionModel,
    CrisisClusterModel,
    DataQualityMetricModel,
    EventModel,
    IngestionJobModel,
    SourceHealthModel,
)
from app.infrastructure.database.session import get_session_factory
from app.monitoring.metrics import (
    ACTIVE_EVENTS_GAUGE,
    ANOMALIES_7D,
    CIRCUIT_BREAKER_OPEN,
    CLUSTER_COUNT,
    DATA_QUALITY_SCORE,
    EVENTS_INGESTED_24H,
    INGESTION_JOBS_24H,
    SOURCE_CONSECUTIVE_FAILURES,
    SOURCE_RESPONSE_TIME_MS,
    UNACKNOWLEDGED_ALERTS,
)

logger = get_logger(__name__)

QUALITY_DIMENSIONS = ("completeness", "freshness", "consistency", "validity", "overall")


async def refresh_db_metrics() -> None:
    now = datetime.now(UTC)
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)

    factory = get_session_factory()
    async with factory() as session:
        active = (
            await session.execute(
                select(EventModel.event_type, func.count(EventModel.id))
                .where(EventModel.status == "active")
                .group_by(EventModel.event_type)
            )
        ).all()
        ingested = (
            await session.execute(
                select(EventModel.source, func.count(EventModel.id))
                .where(EventModel.ingested_at >= day_ago)
                .group_by(EventModel.source)
            )
        ).all()
        jobs = (
            await session.execute(
                select(IngestionJobModel.source, IngestionJobModel.status, func.count())
                .where(IngestionJobModel.started_at >= day_ago)
                .group_by(IngestionJobModel.source, IngestionJobModel.status)
            )
        ).all()
        clusters = (await session.execute(select(func.count(CrisisClusterModel.id)))).scalar() or 0
        health = (await session.execute(select(SourceHealthModel))).scalars().all()
        alerts = (
            await session.execute(
                select(AlertModel.severity, func.count(AlertModel.id))
                .where(AlertModel.acknowledged.is_not(True))
                .group_by(AlertModel.severity)
            )
        ).all()
        anomalies = (
            await session.execute(
                select(AnomalyDetectionModel.anomaly_type, func.count(AnomalyDetectionModel.id))
                .where(
                    AnomalyDetectionModel.is_anomaly,
                    AnomalyDetectionModel.detected_at >= week_ago,
                )
                .group_by(AnomalyDetectionModel.anomaly_type)
            )
        ).all()
        latest_quality = (
            (
                await session.execute(
                    select(DataQualityMetricModel)
                    .order_by(DataQualityMetricModel.measured_at.desc())
                    .limit(50)
                )
            )
            .scalars()
            .all()
        )

    ACTIVE_EVENTS_GAUGE.clear()
    for event_type, count in active:
        ACTIVE_EVENTS_GAUGE.labels(event_type=event_type).set(count)

    EVENTS_INGESTED_24H.clear()
    for source, count in ingested:
        EVENTS_INGESTED_24H.labels(source=source).set(count)

    INGESTION_JOBS_24H.clear()
    for source, status, count in jobs:
        INGESTION_JOBS_24H.labels(source=source, status=status).set(count)

    CLUSTER_COUNT.set(clusters)

    CIRCUIT_BREAKER_OPEN.clear()
    SOURCE_CONSECUTIVE_FAILURES.clear()
    SOURCE_RESPONSE_TIME_MS.clear()
    for row in health:
        CIRCUIT_BREAKER_OPEN.labels(source=row.source).set(1 if row.circuit_breaker_open else 0)
        SOURCE_CONSECUTIVE_FAILURES.labels(source=row.source).set(row.consecutive_failures or 0)
        SOURCE_RESPONSE_TIME_MS.labels(source=row.source).set(row.average_response_ms or 0.0)

    UNACKNOWLEDGED_ALERTS.clear()
    for severity, count in alerts:
        UNACKNOWLEDGED_ALERTS.labels(severity=severity).set(count)

    ANOMALIES_7D.clear()
    for anomaly_type, count in anomalies:
        ANOMALIES_7D.labels(anomaly_type=anomaly_type or "unclassified").set(count)

    DATA_QUALITY_SCORE.clear()
    seen: set[str] = set()
    for metric in latest_quality:
        if metric.source in seen:
            continue
        seen.add(metric.source)
        for dimension in QUALITY_DIMENSIONS:
            DATA_QUALITY_SCORE.labels(source=metric.source, dimension=dimension).set(
                getattr(metric, f"{dimension}_score") or 0.0
            )


async def metrics_refresh_loop() -> None:
    while True:
        try:
            await refresh_db_metrics()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("metrics_refresh_failed", error=str(exc))
        await asyncio.sleep(settings.METRICS_REFRESH_INTERVAL_SECONDS)


async def stop_task(task: asyncio.Task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await task
