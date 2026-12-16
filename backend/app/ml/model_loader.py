import hashlib
import hmac
import json
import os
import pickle
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import sklearn

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

MANIFEST_FILENAME = "manifest.json"


class UntrustedModelError(Exception):
    pass


def _model_dir() -> Path:
    return Path(settings.ML_MODEL_DIR).resolve()


def _read_manifest(model_dir: Path) -> dict[str, dict[str, str]]:
    manifest_path = model_dir / MANIFEST_FILENAME
    if not manifest_path.is_file():
        return {}
    with open(manifest_path, encoding="utf-8") as handle:
        data = json.load(handle)
    artifacts = data.get("artifacts", {}) if isinstance(data, dict) else {}
    return artifacts if isinstance(artifacts, dict) else {}


def _atomic_write(path: Path, payload: bytes) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def load_trusted_pickle(filename: str) -> Any | None:
    model_dir = _model_dir()
    path = (model_dir / filename).resolve()
    if path.parent != model_dir:
        raise UntrustedModelError(f"{filename} resolves outside the model directory")
    if not path.is_file():
        return None

    entry = _read_manifest(model_dir).get(filename)
    if not entry:
        raise UntrustedModelError(f"{filename} is not listed in {MANIFEST_FILENAME}")

    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if not hmac.compare_digest(digest, str(entry.get("sha256", ""))):
        raise UntrustedModelError(f"{filename} does not match its recorded SHA-256 digest")

    recorded_version = entry.get("sklearn_version")
    if recorded_version != sklearn.__version__:
        raise UntrustedModelError(
            f"{filename} was serialized with scikit-learn {recorded_version}, "
            f"runtime is {sklearn.__version__}"
        )

    return pickle.loads(payload)


def save_trusted_pickle(filename: str, obj: Any) -> None:
    model_dir = _model_dir()
    model_dir.mkdir(parents=True, exist_ok=True)
    path = (model_dir / filename).resolve()
    if path.parent != model_dir:
        raise UntrustedModelError(f"{filename} resolves outside the model directory")

    payload = pickle.dumps(obj)
    _atomic_write(path, payload)

    artifacts = _read_manifest(model_dir)
    artifacts[filename] = {
        "sha256": hashlib.sha256(payload).hexdigest(),
        "sklearn_version": sklearn.__version__,
        "created_at": datetime.now(UTC).isoformat(),
    }
    manifest = json.dumps({"artifacts": artifacts}, indent=2, sort_keys=True) + "\n"
    _atomic_write(model_dir / MANIFEST_FILENAME, manifest.encode("utf-8"))
    logger.info("model_artifact_saved", filename=filename)
