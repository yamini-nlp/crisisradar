import hashlib
import json
import os
import pickle
import tempfile
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

MANIFEST_FILENAME = "manifest.json"

CELERY_TASKS: dict[str, tuple[str, str]] = {
    "usgs": ("app.workers.tasks.ingest_usgs", "ingestion"),
    "nasa_eonet": ("app.workers.tasks.ingest_nasa_eonet", "ingestion"),
    "reliefweb": ("app.workers.tasks.ingest_reliefweb", "ingestion"),
    "score_events": ("app.workers.tasks.score_events", "ml"),
    "cluster_events": ("app.workers.tasks.cluster_events", "ml"),
    "check_alert_rules": ("app.workers.tasks.check_alert_rules", "alerts"),
    "compute_data_quality": ("app.workers.tasks.compute_data_quality", "quality"),
}


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} must be set")
    return value


def get_db_url() -> str:
    url = _require_env("CRISISRADAR_DB_URL")
    return url.replace("postgresql+asyncpg://", "postgresql://")


def create_sync_engine() -> Engine:
    return create_engine(get_db_url(), pool_pre_ping=True)


def get_celery_app():
    from celery import Celery

    broker_url = _require_env("CRISISRADAR_BROKER_URL")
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


def _atomic_write(path: str, payload: bytes) -> None:
    directory = os.path.dirname(path)
    fd, tmp_name = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def save_trusted_pickle(model_dir: str, filename: str, obj: Any) -> None:
    import sklearn

    os.makedirs(model_dir, exist_ok=True)
    payload = pickle.dumps(obj)
    _atomic_write(os.path.join(model_dir, filename), payload)

    manifest_path = os.path.join(model_dir, MANIFEST_FILENAME)
    artifacts: dict[str, Any] = {}
    if os.path.isfile(manifest_path):
        with open(manifest_path, encoding="utf-8") as handle:
            artifacts = json.load(handle).get("artifacts", {})
    artifacts[filename] = {
        "sha256": hashlib.sha256(payload).hexdigest(),
        "sklearn_version": sklearn.__version__,
        "created_at": datetime.now(UTC).isoformat(),
    }
    manifest = json.dumps({"artifacts": artifacts}, indent=2, sort_keys=True) + "\n"
    _atomic_write(manifest_path, manifest.encode("utf-8"))
