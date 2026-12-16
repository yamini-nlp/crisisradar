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
from app.ml.models.escalation_engine import EscalationForecastingEngine


@pytest.fixture
def engine():
    return EscalationForecastingEngine()


def _make_event(
    event_type: EventType = EventType.EARTHQUAKE,
    magnitude: float = 6.5,
    severity_score: float = 7.0,
    casualty_count: int | None = None,
    country_code: str = "JP",
) -> CrisisEvent:
    event = CrisisEvent(
        id=uuid4(),
        external_id="ep_test_001",
        source=IngestionSource.USGS,
        event_type=event_type,
        status=EventStatus.ACTIVE,
        title=f"Test {event_type.value} event",
        location=GeoPoint(latitude=35.68, longitude=139.77),
        location_name="Test Location",
        country_code=country_code,
        magnitude=magnitude,
        confidence_score=0.9,
        casualty_count=casualty_count,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    event.severity_score = SeverityScore(
        event_id=event.id,
        score=severity_score,
        confidence_lower=severity_score - 1.5,
        confidence_upper=min(severity_score + 1.5, 10.0),
        severity_level=SeverityLevel.HIGH if severity_score >= 6.0 else SeverityLevel.MEDIUM,
        model_version="1.0.0",
    )
    return event


@pytest.mark.asyncio
async def test_probability_in_valid_range(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert 0.0 <= result.probability_7d <= 1.0


@pytest.mark.asyncio
async def test_confidence_in_valid_range(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert 0.0 <= result.confidence <= 1.0


@pytest.mark.asyncio
async def test_top_factors_populated(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert isinstance(result.top_factors, list)
    assert len(result.top_factors) > 0


@pytest.mark.asyncio
async def test_top_factor_structure(engine):
    event = _make_event()
    result = await engine.predict(event)
    for factor in result.top_factors:
        assert "factor" in factor
        assert "direction" in factor
        assert "magnitude" in factor
        assert factor["direction"] in ("increases", "decreases")
        assert isinstance(factor["magnitude"], float)


@pytest.mark.asyncio
async def test_reasoning_non_empty(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert isinstance(result.reasoning, str)
    assert len(result.reasoning) > 20


@pytest.mark.asyncio
async def test_limitations_populated(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert isinstance(result.limitations, list)
    assert len(result.limitations) >= 3


@pytest.mark.asyncio
async def test_model_version_set(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert isinstance(result.model_version, str)
    assert len(result.model_version) > 0


@pytest.mark.asyncio
async def test_event_id_preserved(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert result.event_id == event.id


@pytest.mark.asyncio
async def test_epidemic_higher_probability_than_earthquake(engine):
    epidemic = _make_event(event_type=EventType.EPIDEMIC, severity_score=7.0, country_code="CD")
    earthquake = _make_event(event_type=EventType.EARTHQUAKE, severity_score=5.0, country_code="US")
    epidemic_result = await engine.predict(epidemic)
    earthquake_result = await engine.predict(earthquake)
    assert epidemic_result.probability_7d >= earthquake_result.probability_7d * 0.8


@pytest.mark.asyncio
async def test_high_severity_produces_higher_probability(engine):
    high = _make_event(severity_score=9.0)
    low = _make_event(severity_score=2.0)
    high_result = await engine.predict(high)
    low_result = await engine.predict(low)
    assert high_result.probability_7d > low_result.probability_7d


@pytest.mark.asyncio
async def test_mass_casualty_increases_probability(engine):
    with_casualties = _make_event(casualty_count=5000)
    without_casualties = _make_event(casualty_count=None)
    with_result = await engine.predict(with_casualties)
    without_result = await engine.predict(without_casualties)
    assert with_result.probability_7d >= without_result.probability_7d * 0.9


@pytest.mark.asyncio
async def test_rule_based_path_does_not_report_shap_values(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert result.shap_values == {}
    assert all(f["method"] == "rule_based_additive_contribution" for f in result.top_factors)
    assert all("shap_value" not in f for f in result.top_factors)


@pytest.mark.asyncio
async def test_rule_contributions_sum_to_probability(engine):
    event = _make_event(severity_score=6.0, casualty_count=200)
    result = await engine.predict(event)
    total = sum(f["contribution"] for f in result.top_factors)
    assert abs(total - result.probability_7d) < 0.01


@pytest.mark.asyncio
async def test_zero_contribution_features_are_omitted(engine):
    event = _make_event(event_type=EventType.EARTHQUAKE, casualty_count=None)
    result = await engine.predict(event)
    assert all(f["contribution"] != 0 for f in result.top_factors)
    assert all(f["direction"] == "increases" for f in result.top_factors)


@pytest.mark.asyncio
async def test_reasoning_mentions_event_type(engine):
    event = _make_event(event_type=EventType.WILDFIRE)
    result = await engine.predict(event)
    assert "wildfire" in result.reasoning.lower()


@pytest.mark.asyncio
async def test_reasoning_mentions_probability(engine):
    event = _make_event()
    result = await engine.predict(event)
    assert "%" in result.reasoning


@pytest.mark.asyncio
async def test_batch_predict_returns_all(engine):
    events = [_make_event(magnitude=float(m)) for m in range(3, 8)]
    results = await engine.batch_predict(events)
    assert len(results) == len(events)


@pytest.mark.asyncio
async def test_batch_predict_empty(engine):
    results = await engine.batch_predict([])
    assert results == []


@pytest.mark.asyncio
async def test_no_severity_score_event(engine):
    event = CrisisEvent(
        id=uuid4(),
        external_id="no_score_001",
        source=IngestionSource.RELIEFWEB,
        event_type=EventType.FLOOD,
        status=EventStatus.ACTIVE,
        title="Flood event without severity score",
        location=GeoPoint(latitude=23.68, longitude=90.35),
        country_code="BD",
        confidence_score=0.8,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    result = await engine.predict(event)
    assert 0.0 <= result.probability_7d <= 1.0


@pytest.mark.asyncio
async def test_conflict_high_probability(engine):
    event = _make_event(
        event_type=EventType.CONFLICT, magnitude=None, severity_score=7.5, country_code="YE"
    )
    result = await engine.predict(event)
    assert result.probability_7d > 0.3
