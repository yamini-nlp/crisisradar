import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from sklearn.ensemble import GradientBoostingClassifier

from app.core.config import settings
from app.domain.entities.crisis_event import CrisisEvent, EventType, IngestionSource
from app.ml.model_loader import UntrustedModelError, load_trusted_pickle, save_trusted_pickle
from app.ml.models.escalation_engine import METHOD_SHAP, EscalationForecastingEngine

COMMITTED = Path(__file__).resolve().parents[2] / "ml_models"


@pytest.fixture
def model_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "ML_MODEL_DIR", str(tmp_path))
    return tmp_path


def test_committed_models_load_with_manifest(monkeypatch):
    monkeypatch.setattr(settings, "ML_MODEL_DIR", str(COMMITTED))
    assert load_trusted_pickle("anomaly_model.pkl") is not None
    assert load_trusted_pickle("anomaly_scaler.pkl") is not None


def test_missing_artifact_returns_none(model_dir):
    assert load_trusted_pickle("absent.pkl") is None


def test_round_trip_save_and_load(model_dir):
    save_trusted_pickle("thing.pkl", {"a": 1})
    assert load_trusted_pickle("thing.pkl") == {"a": 1}


def test_unlisted_artifact_rejected(model_dir):
    shutil.copy(COMMITTED / "anomaly_scaler.pkl", model_dir / "anomaly_scaler.pkl")
    with pytest.raises(UntrustedModelError, match="not listed"):
        load_trusted_pickle("anomaly_scaler.pkl")


def test_modified_artifact_rejected(model_dir):
    save_trusted_pickle("thing.pkl", {"a": 1})
    with open(model_dir / "thing.pkl", "ab") as handle:
        handle.write(b"tamper")
    with pytest.raises(UntrustedModelError, match="SHA-256"):
        load_trusted_pickle("thing.pkl")


def test_version_mismatch_rejected(model_dir):
    save_trusted_pickle("thing.pkl", {"a": 1})
    manifest_path = model_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["artifacts"]["thing.pkl"]["sklearn_version"] = "0.0.1"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(UntrustedModelError, match="scikit-learn"):
        load_trusted_pickle("thing.pkl")


def test_path_traversal_rejected(model_dir):
    with pytest.raises(UntrustedModelError, match="outside"):
        load_trusted_pickle("../outside.pkl")


@pytest.mark.asyncio
async def test_escalation_engine_reports_real_shap_values(model_dir):
    rng = np.random.default_rng(0)
    features = rng.random((300, 15))
    labels = (features[:, 0] + features[:, 2] > 1.0).astype(int)
    save_trusted_pickle(
        "escalation_model.pkl", GradientBoostingClassifier(n_estimators=20).fit(features, labels)
    )

    engine = EscalationForecastingEngine()
    event = CrisisEvent(
        external_id="shap-1",
        source=IngestionSource.USGS,
        event_type=EventType.EARTHQUAKE,
        magnitude=6.0,
        country_code="JP",
    )
    prediction = await engine.predict(event)

    assert prediction.shap_values
    assert prediction.top_factors
    assert all(f["method"] == METHOD_SHAP for f in prediction.top_factors)
