import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)

celery_app = Celery(
    "crisisradar",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.workers.tasks.ingest_usgs": {"queue": "ingestion"},
        "app.workers.tasks.ingest_nasa_eonet": {"queue": "ingestion"},
        "app.workers.tasks.ingest_reliefweb": {"queue": "ingestion"},
        "app.workers.tasks.score_events": {"queue": "ml"},
        "app.workers.tasks.predict_escalations": {"queue": "ml"},
        "app.workers.tasks.detect_anomalies": {"queue": "ml"},
        "app.workers.tasks.cluster_events": {"queue": "ml"},
        "app.workers.tasks.process_nlp": {"queue": "nlp"},
        "app.workers.tasks.check_alert_rules": {"queue": "alerts"},
        "app.workers.tasks.compute_data_quality": {"queue": "quality"},
    },
    beat_schedule={
        "ingest-usgs-every-15min": {
            "task": "app.workers.tasks.ingest_usgs",
            "schedule": settings.INGESTION_INTERVAL_SECONDS,
        },
        "ingest-nasa-every-15min": {
            "task": "app.workers.tasks.ingest_nasa_eonet",
            "schedule": settings.INGESTION_INTERVAL_SECONDS,
        },
        "ingest-reliefweb-every-15min": {
            "task": "app.workers.tasks.ingest_reliefweb",
            "schedule": settings.INGESTION_INTERVAL_SECONDS,
        },
        "score-events-every-5min": {
            "task": "app.workers.tasks.score_events",
            "schedule": 300,
        },
        "cluster-events-every-30min": {
            "task": "app.workers.tasks.cluster_events",
            "schedule": 1800,
        },
        "check-alerts-every-5min": {
            "task": "app.workers.tasks.check_alert_rules",
            "schedule": 300,
        },
        "data-quality-hourly": {
            "task": "app.workers.tasks.compute_data_quality",
            "schedule": crontab(minute=0),
        },
    },
)
