import math
import statistics
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2.shape import to_shape
from sqlalchemy import and_, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.api.v1.schemas import (
    AlertRuleCreateSchema,
    EventStatsSchema,
    TrendAnalysisSchema,
)
from app.core.logging import get_logger
from app.infrastructure.database.models.orm_models import (
    AlertModel,
    AlertRuleModel,
    AnomalyDetectionModel,
    CrisisClusterModel,
    DataQualityMetricModel,
    EscalationPredictionModel,
    EventModel,
    ModelVersionModel,
    SeverityScoreModel,
    SourceHealthModel,
)
from app.infrastructure.database.session import get_db

logger = get_logger(__name__)

AUTH_DEPENDENCIES = [Depends(get_current_user)]

ANOMALY_MIN_BUCKETS = 7
ANOMALY_SCORE_THRESHOLD = 3.5
MAD_NORMALIZER = 0.6745
MEAN_AD_NORMALIZER = 1.253314

stats_router = APIRouter(prefix="/stats", tags=["Statistics"], dependencies=AUTH_DEPENDENCIES)
clusters_router = APIRouter(prefix="/clusters", tags=["Clusters"], dependencies=AUTH_DEPENDENCIES)
anomalies_router = APIRouter(
    prefix="/anomalies", tags=["Anomalies"], dependencies=AUTH_DEPENDENCIES
)
alerts_router = APIRouter(prefix="/alerts", tags=["Alerts"], dependencies=AUTH_DEPENDENCIES)
models_router = APIRouter(prefix="/models", tags=["ML Models"], dependencies=AUTH_DEPENDENCIES)
quality_router = APIRouter(prefix="/quality", tags=["Data Quality"], dependencies=AUTH_DEPENDENCIES)


def detect_anomalous_buckets(counts: list[int]) -> list[int]:
    if len(counts) < ANOMALY_MIN_BUCKETS:
        return []
    center = statistics.median(counts)
    deviations = [abs(c - center) for c in counts]
    mad = statistics.median(deviations)
    if mad > 0:
        scale = mad / MAD_NORMALIZER
    else:
        mean_ad = statistics.fmean(deviations)
        if mean_ad == 0:
            return []
        scale = MEAN_AD_NORMALIZER * mean_ad
    return [i for i, c in enumerate(counts) if abs(c - center) / scale > ANOMALY_SCORE_THRESHOLD]


@stats_router.get("", response_model=EventStatsSchema, summary="Global statistics")
async def get_stats(db: AsyncSession = Depends(get_db)):
    now = datetime.now(UTC)
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)

    total_result = await db.execute(select(func.count(EventModel.id)))
    total_events = total_result.scalar() or 0

    active_result = await db.execute(
        select(func.count(EventModel.id)).where(EventModel.status == "active")
    )
    active_events = active_result.scalar() or 0

    day_result = await db.execute(
        select(func.count(EventModel.id)).where(EventModel.occurred_at >= day_ago)
    )
    events_last_24h = day_result.scalar() or 0

    week_result = await db.execute(
        select(func.count(EventModel.id)).where(EventModel.occurred_at >= week_ago)
    )
    events_last_7d = week_result.scalar() or 0

    avg_severity_result = await db.execute(select(func.avg(SeverityScoreModel.score)))
    avg_severity = float(avg_severity_result.scalar() or 0.0)

    critical_result = await db.execute(
        select(func.count(SeverityScoreModel.id)).where(
            SeverityScoreModel.severity_level == "critical"
        )
    )
    critical_events = critical_result.scalar() or 0

    type_counts_result = await db.execute(
        select(EventModel.event_type, func.count(EventModel.id).label("cnt")).group_by(
            EventModel.event_type
        )
    )
    events_by_type = {row.event_type: row.cnt for row in type_counts_result}

    source_counts_result = await db.execute(
        select(EventModel.source, func.count(EventModel.id).label("cnt")).group_by(
            EventModel.source
        )
    )
    events_by_source = {row.source: row.cnt for row in source_counts_result}

    country_result = await db.execute(
        select(EventModel.country_code, func.count(EventModel.id).label("cnt"))
        .where(EventModel.country_code != "")
        .group_by(EventModel.country_code)
        .order_by(func.count(EventModel.id).desc())
        .limit(10)
    )
    top_countries = [{"country_code": row.country_code, "count": row.cnt} for row in country_result]

    total_recent = events_last_7d or 1
    anomaly_result = await db.execute(
        select(func.count(AnomalyDetectionModel.id)).where(
            and_(AnomalyDetectionModel.is_anomaly, AnomalyDetectionModel.detected_at >= week_ago)
        )
    )
    anomaly_count = anomaly_result.scalar() or 0
    anomaly_rate = round(anomaly_count / total_recent, 4)

    high_escalation_result = await db.execute(
        select(func.count(EscalationPredictionModel.id)).where(
            EscalationPredictionModel.probability_7d >= 0.7
        )
    )
    high_escalation_count = high_escalation_result.scalar() or 0

    return EventStatsSchema(
        total_events=total_events,
        active_events=active_events,
        events_last_24h=events_last_24h,
        events_last_7d=events_last_7d,
        average_severity=round(avg_severity, 3),
        critical_events=critical_events,
        events_by_type=events_by_type,
        events_by_source=events_by_source,
        top_affected_countries=top_countries,
        anomaly_rate=anomaly_rate,
        high_escalation_count=high_escalation_count,
    )


@stats_router.get("/trends", response_model=TrendAnalysisSchema, summary="Temporal trend analysis")
async def get_trends(
    interval: str = Query("day", pattern="^(hour|day|week|month)$"),
    event_type: str | None = Query(None, max_length=50),
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    end = datetime.now(UTC)
    start = end - timedelta(days=days)

    conditions = [EventModel.occurred_at >= start, EventModel.occurred_at <= end]
    if event_type:
        conditions.append(EventModel.event_type == event_type)

    counts = (
        select(
            func.date_trunc(interval, EventModel.occurred_at).label("bucket"),
            func.count(EventModel.id).label("count"),
        )
        .where(and_(*conditions))
        .group_by("bucket")
        .subquery()
    )
    buckets = select(
        func.generate_series(
            func.date_trunc(interval, start),
            func.date_trunc(interval, end),
            text(f"interval '1 {interval}'"),
        ).label("bucket")
    ).subquery()
    query = (
        select(buckets.c.bucket, func.coalesce(counts.c.count, 0).label("count"))
        .select_from(buckets.outerjoin(counts, counts.c.bucket == buckets.c.bucket))
        .order_by(buckets.c.bucket)
    )
    rows = (await db.execute(query)).all()

    series = [{"timestamp": row.bucket, "count": int(row.count)} for row in rows]
    total = sum(r["count"] for r in series)

    trend_direction = "stable"
    trend_pct = 0.0
    if len(series) >= 2:
        first_half = sum(r["count"] for r in series[: len(series) // 2]) or 1
        second_half = sum(r["count"] for r in series[len(series) // 2 :])
        trend_pct = round((second_half - first_half) / first_half * 100, 2)
        if trend_pct > 10:
            trend_direction = "increasing"
        elif trend_pct < -10:
            trend_direction = "decreasing"

    anomaly_periods = [
        series[i]["timestamp"] for i in detect_anomalous_buckets([r["count"] for r in series])
    ]

    return {
        "interval": interval,
        "event_type": event_type,
        "start_date": start,
        "end_date": end,
        "series": series,
        "total_events": total,
        "trend_direction": trend_direction,
        "trend_percentage_change": trend_pct,
        "anomaly_periods": anomaly_periods,
    }


@clusters_router.get("", summary="List geospatial clusters")
async def list_clusters(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(CrisisClusterModel).order_by(CrisisClusterModel.updated_at.desc())
    )
    clusters = result.scalars().all()

    output = []
    for c in clusters:
        centroid_shape = to_shape(c.centroid)
        output.append(
            {
                "id": str(c.id),
                "cluster_label": c.cluster_label,
                "centroid": {"latitude": centroid_shape.y, "longitude": centroid_shape.x},
                "event_count": c.event_count,
                "radius_km": c.radius_km,
                "dominant_event_type": c.dominant_event_type,
                "average_severity": c.average_severity,
                "bounding_box": c.bounding_box,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
        )
    return output


@anomalies_router.get("", summary="List detected anomalies")
async def list_anomalies(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    anomalies_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    query = select(AnomalyDetectionModel)
    if anomalies_only:
        query = query.where(AnomalyDetectionModel.is_anomaly)
    query = query.order_by(AnomalyDetectionModel.detected_at.desc())

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar() or 0

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    anomalies = result.scalars().all()

    items = [
        {
            "id": str(a.id),
            "event_id": str(a.event_id),
            "anomaly_score": a.anomaly_score,
            "is_anomaly": a.is_anomaly,
            "anomaly_type": a.anomaly_type,
            "description": a.description,
            "detected_at": a.detected_at.isoformat(),
            "contributing_features": a.contributing_features,
        }
        for a in anomalies
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 1,
    }


@alerts_router.get("", summary="List alerts")
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    acknowledged: bool | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(AlertModel)
    if acknowledged is not None:
        query = query.where(AlertModel.acknowledged == acknowledged)
    query = query.order_by(AlertModel.triggered_at.desc())

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar() or 0

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    alerts = result.scalars().all()

    items = [
        {
            "id": str(a.id),
            "rule_id": str(a.rule_id),
            "event_id": str(a.event_id) if a.event_id else None,
            "cluster_id": str(a.cluster_id) if a.cluster_id else None,
            "title": a.title,
            "message": a.message,
            "severity": a.severity,
            "triggered_at": a.triggered_at.isoformat(),
            "delivered_at": a.delivered_at.isoformat() if a.delivered_at else None,
            "delivery_status": a.delivery_status,
            "acknowledged": bool(a.acknowledged),
            "acknowledged_by": a.acknowledged_by,
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "reasoning": a.reasoning or {},
        }
        for a in alerts
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 1,
    }


@alerts_router.post("/rules", summary="Create alert rule", status_code=201)
async def create_alert_rule(
    payload: AlertRuleCreateSchema,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rule = AlertRuleModel(
        id=uuid.uuid4(),
        name=payload.name,
        description=payload.description,
        rule_type=payload.rule_type,
        conditions=payload.conditions,
        notification_channels=payload.notification_channels,
        webhook_url=payload.webhook_url,
        email_recipients=payload.email_recipients,
        slack_channel=payload.slack_channel,
        cooldown_minutes=payload.cooldown_minutes,
        created_by=current_user["username"],
    )
    db.add(rule)
    await db.flush()
    await db.refresh(rule)
    return {
        "id": str(rule.id),
        "name": rule.name,
        "rule_type": rule.rule_type,
        "is_active": rule.is_active,
        "created_at": rule.created_at.isoformat(),
    }


@alerts_router.patch("/{alert_id}/acknowledge", summary="Acknowledge alert")
async def acknowledge_alert(
    alert_id: UUID,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(AlertModel).where(AlertModel.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    alert.acknowledged_by = current_user["username"]
    alert.acknowledged_at = datetime.now(UTC)
    await db.flush()
    return {"id": str(alert.id), "acknowledged": True}


@models_router.get("", summary="List ML model versions")
async def list_models(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ModelVersionModel).order_by(ModelVersionModel.created_at.desc())
    )
    models = result.scalars().all()
    return [
        {
            "id": str(m.id),
            "model_name": m.model_name,
            "version": m.version,
            "model_type": m.model_type,
            "metrics": m.metrics,
            "feature_importance": m.feature_importance,
            "training_samples": m.training_samples,
            "training_duration_seconds": m.training_duration_seconds or 0.0,
            "is_active": m.is_active,
            "created_at": m.created_at.isoformat(),
            "deployed_at": m.deployed_at.isoformat() if m.deployed_at else None,
        }
        for m in models
    ]


@quality_router.get("", summary="Data quality metrics")
async def get_quality(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(DataQualityMetricModel).order_by(DataQualityMetricModel.measured_at.desc()).limit(50)
    )
    metrics = result.scalars().all()

    source_latest: dict[str, Any] = {}
    for m in metrics:
        if m.source not in source_latest:
            source_latest[m.source] = {
                "id": str(m.id),
                "source": m.source,
                "completeness_score": m.completeness_score,
                "freshness_score": m.freshness_score,
                "consistency_score": m.consistency_score,
                "validity_score": m.validity_score,
                "overall_score": m.overall_score,
                "record_count": m.record_count,
                "null_rate": m.null_rate,
                "duplicate_rate": m.duplicate_rate,
                "schema_drift_detected": m.schema_drift_detected,
                "measured_at": m.measured_at.isoformat(),
                "details": m.details,
            }

    source_health_result = await db.execute(select(SourceHealthModel))
    source_health = source_health_result.scalars().all()
    health_list = [
        {
            "source": sh.source,
            "is_healthy": sh.is_healthy,
            "consecutive_failures": sh.consecutive_failures,
            "average_response_ms": sh.average_response_ms,
            "events_ingested_24h": sh.events_ingested_24h,
            "circuit_breaker_open": sh.circuit_breaker_open,
            "last_successful_fetch": sh.last_successful_fetch.isoformat()
            if sh.last_successful_fetch
            else None,
            "last_failed_fetch": sh.last_failed_fetch.isoformat() if sh.last_failed_fetch else None,
            "error_message": sh.error_message,
            "checked_at": sh.checked_at.isoformat(),
        }
        for sh in source_health
    ]

    return {
        "quality_by_source": list(source_latest.values()),
        "source_health": health_list,
        "overall_health_score": round(
            sum(m["overall_score"] for m in source_latest.values()) / max(len(source_latest), 1), 3
        ),
    }
