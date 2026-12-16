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
)
from app.ml.models.severity_engine import SeverityScoringEngine


@pytest.fixture
def engine():
    return SeverityScoringEngine()


@pytest.fixture
def earthquake_event():
    return CrisisEvent(
        id=uuid4(),
        external_id="test_earthquake_001",
        source=IngestionSource.USGS,
        event_type=EventType.EARTHQUAKE,
        status=EventStatus.ACTIVE,
        title="M7.2 Earthquake near Tokyo, Japan",
        description="A major earthquake struck near Tokyo.",
        location=GeoPoint(latitude=35.68, longitude=139.77),
        location_name="Near Tokyo, Japan",
        country_code="JP",
        magnitude=7.2,
        magnitude_unit="Richter",
        confidence_score=0.95,
        source_url="https://earthquake.usgs.gov/earthquakes/eventpage/test001",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        tags=["earthquake", "major", "japan"],
    )


@pytest.fixture
def minor_earthquake_event():
    return CrisisEvent(
        id=uuid4(),
        external_id="test_earthquake_002",
        source=IngestionSource.USGS,
        event_type=EventType.EARTHQUAKE,
        status=EventStatus.MONITORING,
        title="M2.8 Earthquake in rural Nevada",
        description="A minor earthquake in remote area.",
        location=GeoPoint(latitude=39.5, longitude=-116.2),
        location_name="Rural Nevada, USA",
        country_code="US",
        magnitude=2.8,
        magnitude_unit="Richter",
        confidence_score=0.7,
        source_url="https://earthquake.usgs.gov/earthquakes/eventpage/test002",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        tags=["earthquake", "minor"],
    )


@pytest.fixture
def epidemic_event():
    return CrisisEvent(
        id=uuid4(),
        external_id="rw_epidemic_001",
        source=IngestionSource.RELIEFWEB,
        event_type=EventType.EPIDEMIC,
        status=EventStatus.ACTIVE,
        title="Cholera Outbreak in Eastern DRC",
        description="Severe cholera epidemic affecting thousands.",
        location=GeoPoint(latitude=-4.3, longitude=27.5),
        location_name="Eastern DRC",
        country_code="CD",
        magnitude=None,
        casualty_count=450,
        displacement_count=12000,
        affected_area_km2=15000,
        confidence_score=0.88,
        source_url="https://reliefweb.int/disaster/ep-2025-000001-cod",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        tags=["epidemic", "cholera", "drc"],
    )


@pytest.mark.asyncio
async def test_severity_score_range(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert 0.0 <= result.score <= 10.0


@pytest.mark.asyncio
async def test_severity_confidence_interval_valid(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert result.confidence_lower <= result.score
    assert result.score <= result.confidence_upper
    assert result.confidence_lower >= 0.0
    assert result.confidence_upper <= 10.0


@pytest.mark.asyncio
async def test_high_magnitude_produces_high_severity(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert result.score >= 5.0, f"Expected severity >= 5 for M7.2 earthquake, got {result.score}"


@pytest.mark.asyncio
async def test_low_magnitude_produces_lower_severity(engine, minor_earthquake_event):
    result = await engine.compute_severity(minor_earthquake_event)
    assert result.score < 5.0, f"Expected severity < 5 for M2.8 earthquake, got {result.score}"


@pytest.mark.asyncio
async def test_major_earthquake_higher_than_minor(engine, earthquake_event, minor_earthquake_event):
    major_result = await engine.compute_severity(earthquake_event)
    minor_result = await engine.compute_severity(minor_earthquake_event)
    assert major_result.score > minor_result.score


@pytest.mark.asyncio
async def test_severity_level_enum_assigned(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert result.severity_level in list(SeverityLevel)


@pytest.mark.asyncio
async def test_critical_level_for_high_score(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    if result.score >= 8.0:
        assert result.severity_level == SeverityLevel.CRITICAL
    elif result.score >= 6.0:
        assert result.severity_level == SeverityLevel.HIGH


@pytest.mark.asyncio
async def test_feature_contributions_populated(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert len(result.feature_contributions) > 0
    assert all(isinstance(v, float) for v in result.feature_contributions.values())


@pytest.mark.asyncio
async def test_explanation_metadata_present(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert "primary_drivers" in result.explanation
    assert "limitations" in result.explanation
    assert "model_version" in result.explanation
    assert isinstance(result.explanation["limitations"], list)


@pytest.mark.asyncio
async def test_model_version_string(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert isinstance(result.model_version, str)
    assert len(result.model_version) > 0


@pytest.mark.asyncio
async def test_event_id_preserved(engine, earthquake_event):
    result = await engine.compute_severity(earthquake_event)
    assert result.event_id == earthquake_event.id


@pytest.mark.asyncio
async def test_epidemic_with_casualties(engine, epidemic_event):
    result = await engine.compute_severity(epidemic_event)
    assert result.score >= 4.0, f"Expected epidemic with casualties >= 4.0, got {result.score}"


@pytest.mark.asyncio
async def test_batch_compute(engine, earthquake_event, minor_earthquake_event, epidemic_event):
    events = [earthquake_event, minor_earthquake_event, epidemic_event]
    results = await engine.batch_compute(events)
    assert len(results) == 3
    for result in results:
        assert 0.0 <= result.score <= 10.0


@pytest.mark.asyncio
async def test_batch_compute_empty(engine):
    results = await engine.batch_compute([])
    assert results == []


@pytest.mark.asyncio
async def test_no_location_event(engine):
    event = CrisisEvent(
        id=uuid4(),
        external_id="no_loc_001",
        source=IngestionSource.RELIEFWEB,
        event_type=EventType.DROUGHT,
        status=EventStatus.ACTIVE,
        title="Severe drought in Sahel region",
        location=None,
        location_name="Sahel, Africa",
        country_code="ML",
        magnitude=None,
        confidence_score=0.8,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    result = await engine.compute_severity(event)
    assert 0.0 <= result.score <= 10.0


@pytest.mark.asyncio
async def test_low_confidence_reduces_score(engine, earthquake_event):
    high_conf_event = earthquake_event
    high_conf_event.confidence_score = 1.0
    high_conf_result = await engine.compute_severity(high_conf_event)

    low_conf_event = CrisisEvent(
        id=uuid4(),
        external_id="low_conf_001",
        source=IngestionSource.USGS,
        event_type=EventType.EARTHQUAKE,
        status=EventStatus.ACTIVE,
        title=earthquake_event.title,
        location=earthquake_event.location,
        country_code=earthquake_event.country_code,
        magnitude=earthquake_event.magnitude,
        confidence_score=0.2,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    low_conf_result = await engine.compute_severity(low_conf_event)
    assert high_conf_result.score >= low_conf_result.score
