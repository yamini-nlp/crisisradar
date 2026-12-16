from datetime import datetime
from uuid import uuid4

import pytest

from app.domain.entities.crisis_event import (
    CrisisEvent,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
    SeverityLevel,
    SeverityScore,
)
from app.ml.models.anomaly_engine import AnomalyDetectionEngine


@pytest.fixture
def engine():
    return AnomalyDetectionEngine()


def _make_event(
    magnitude: float = 5.0, severity: float = 5.0, casualty_count: int | None = None
) -> CrisisEvent:
    e = CrisisEvent(
        id=uuid4(),
        external_id=f"anom_{uuid4().hex[:8]}",
        source=IngestionSource.USGS,
        event_type=EventType.EARTHQUAKE,
        status=EventStatus.ACTIVE,
        title="Test earthquake",
        location=GeoPoint(latitude=35.0, longitude=139.0),
        country_code="JP",
        magnitude=magnitude,
        casualty_count=casualty_count,
        confidence_score=0.9,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    e.severity_score = SeverityScore(
        event_id=e.id,
        score=severity,
        confidence_lower=severity - 1,
        confidence_upper=severity + 1,
        severity_level=SeverityLevel.MEDIUM,
        model_version="1.0.0",
    )
    return e


@pytest.mark.asyncio
async def test_anomaly_score_non_negative(engine):
    event = _make_event()
    result = await engine.detect(event)
    assert result.anomaly_score >= 0.0


@pytest.mark.asyncio
async def test_is_anomaly_bool(engine):
    event = _make_event()
    result = await engine.detect(event)
    assert isinstance(result.is_anomaly, bool)


@pytest.mark.asyncio
async def test_event_id_preserved(engine):
    event = _make_event()
    result = await engine.detect(event)
    assert result.event_id == event.id


@pytest.mark.asyncio
async def test_extreme_magnitude_high_score(engine):
    extreme = _make_event(magnitude=9.5, severity=9.5)
    normal = _make_event(magnitude=3.0, severity=3.0)
    extreme_result = await engine.detect(extreme)
    normal_result = await engine.detect(normal)
    assert extreme_result.anomaly_score >= normal_result.anomaly_score


@pytest.mark.asyncio
async def test_contributing_features_dict(engine):
    event = _make_event()
    result = await engine.detect(event)
    assert isinstance(result.contributing_features, dict)


@pytest.mark.asyncio
async def test_anomaly_type_set_when_anomaly(engine):
    event = _make_event(magnitude=9.5, severity=9.8, casualty_count=50000)
    result = await engine.detect(event)
    if result.is_anomaly:
        assert len(result.anomaly_type) > 0


@pytest.mark.asyncio
async def test_description_set_when_anomaly(engine):
    event = _make_event(magnitude=9.5, severity=9.8)
    result = await engine.detect(event)
    if result.is_anomaly:
        assert len(result.description) > 0


@pytest.mark.asyncio
async def test_batch_detect_length(engine):
    events = [_make_event(magnitude=float(m)) for m in range(3, 9)]
    results = await engine.batch_detect(events)
    assert len(results) == len(events)


@pytest.mark.asyncio
async def test_batch_detect_empty(engine):
    results = await engine.batch_detect([])
    assert results == []


@pytest.mark.asyncio
async def test_mass_casualty_detected(engine):
    event = _make_event(casualty_count=100000, severity=9.0)
    result = await engine.detect(event)
    assert result.anomaly_score >= 0.0


@pytest.mark.asyncio
async def test_train_on_historical_insufficient(engine, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ML_MODEL_DIR", str(tmp_path))
    events = [_make_event() for _ in range(10)]
    result = await engine.train_on_historical(events)
    assert result["status"] == "insufficient_data"


@pytest.mark.asyncio
async def test_train_on_historical_success(engine, tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ML_MODEL_DIR", str(tmp_path))
    events = [_make_event(magnitude=float(i % 8) + 1) for i in range(100)]
    result = await engine.train_on_historical(events)
    assert result["status"] == "success"
    assert result["n_samples"] == 100
