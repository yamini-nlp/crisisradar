import os
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

DEFAULT_DB_URL = "postgresql://crisisradar:crisisradar_secret@postgres:5432/crisisradar"
DEFAULT_BROKER_URL = "amqp://crisisradar:crisisradar_secret@rabbitmq:5672/crisisradar"

CELERY_TASKS: dict[str, tuple[str, str]] = {
    "usgs": ("app.workers.tasks.ingest_usgs", "ingestion"),
    "nasa_eonet": ("app.workers.tasks.ingest_nasa_eonet", "ingestion"),
    "reliefweb": ("app.workers.tasks.ingest_reliefweb", "ingestion"),
    "score_events": ("app.workers.tasks.score_events", "ml"),
    "cluster_events": ("app.workers.tasks.cluster_events", "ml"),
    "check_alert_rules": ("app.workers.tasks.check_alert_rules", "alerts"),
    "compute_data_quality": ("app.workers.tasks.compute_data_quality", "quality"),
}


def get_db_url() -> str:
    url = os.environ.get("CRISISRADAR_DB_URL", DEFAULT_DB_URL)
    return url.replace("postgresql+asyncpg://", "postgresql://")


def create_sync_engine() -> Engine:
    return create_engine(get_db_url(), pool_pre_ping=True)


def get_celery_app():
    from celery import Celery

    broker_url = os.environ.get("CRISISRADAR_BROKER_URL", DEFAULT_BROKER_URL)
    return Celery("crisisradar_airflow", broker=broker_url)


def dispatch_task(key: str) -> dict[str, Any]:
    if key not in CELERY_TASKS:
        raise ValueError(f"Unknown CrisisRadar task: {key}")
    task_name, queue = CELERY_TASKS[key]
    result = get_celery_app().send_task(task_name, queue=queue)
    return {"task": task_name, "queue": queue, "task_id": result.id, "queued": True}


def run_ingestion(source: str) -> dict[str, Any]:
    if source not in ("usgs", "nasa_eonet", "reliefweb"):
        return {"source": source, "queued": False}
    return {"source": source, **dispatch_task(source)}


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}m"
    else:
        return f"{seconds / 3600:.1f}h"


def log_task_result(task_id: str, result: dict[str, Any], duration: float) -> None:
    print(f"[{task_id}] Completed in {format_duration(duration)}: {result}")