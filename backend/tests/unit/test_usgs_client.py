import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.domain.entities.crisis_event import EventType, IngestionSource, GeoPoint
from app.infrastructure.external.clients.usgs_client import USGSClient, CircuitBreaker


SAMPLE_USGS_RESPONSE = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "id": "us7000test1",
            "properties": {
                "mag": 6.5,
                "place": "15 km SE of Kushiro, Japan",
                "time": 1700000000000,
                "status": "reviewed",
                "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000test1",
                "nst": 25,
                "gap": 45,
                "alert": "yellow",
                "tsunami": 0,
                "felt": None,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [144.38, 43.02, 35.0],
            },
        },
        {
            "type": "Feature",
            "id": "us7000test2",
            "properties": {
                "mag": 7.8,
                "place": "Near coast of Chile",
                "time": 1700003600000,
                "status": "reviewed",
                "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000test2",
                "nst": 42,
                "gap": 30,
                "alert": "red",
                "tsunami": 1,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [-70.15, -36.7, 20.0],
            },
        },
        {
            "type": "Feature",
            "id": "us7000test3",
            "properties": {
                "mag": 2.3,
                "place": "5 km NW of Coalinga, CA",
                "time": 1700007200000,
                "status": "automatic",
                "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000test3",
                "nst": 8,
                "gap": 120,
            },
            "geometry": {
                "type": "Point",
                "coordinates": [-120.41, 36.17, 8.5],
            },
        },
    ],
}


def test_circuit_breaker_initial_state():
    cb = CircuitBreaker(failure_threshold=5, timeout_seconds=60)
    assert not cb.is_open


def test_circuit_breaker_opens_after_threshold():
    cb = CircuitBreaker(failure_threshold=3, timeout_seconds=60)
    cb.record_failure()
    assert not cb.is_open
    cb.record_failure()
    assert not cb.is_open
    cb.record_failure()
    assert cb.is_open


def test_circuit_breaker_resets_on_success():
    cb = CircuitBreaker(failure_threshold=3, timeout_seconds=60)
    cb.record_failure()
    cb.record_failure()
    cb.record_failure()
    assert cb.is_open
    cb.record_success()
    assert not cb.is_open


def test_circuit_breaker_half_open_after_timeout():
    import time
    cb = CircuitBreaker(failure_threshold=1, timeout_seconds=1)
    cb.record_failure()
    assert cb.is_open
    time.sleep(1.1)
    assert not cb.is_open


def test_usgs_parse_geojson_valid():
    client = USGSClient()
    events = client._parse_geojson(SAMPLE_USGS_RESPONSE)
    assert len(events) == 3


def test_usgs_parse_feature_earthquake_attributes():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][0]
    event = client._parse_feature(feature)
    assert event is not None
    assert event.event_type == EventType.EARTHQUAKE
    assert event.source == IngestionSource.USGS
    assert event.magnitude == 6.5
    assert event.external_id == "us7000test1"
    assert event.location is not None
    assert abs(event.location.latitude - 43.02) < 0.001
    assert abs(event.location.longitude - 144.38) < 0.001


def test_usgs_parse_feature_high_magnitude():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][1]
    event = client._parse_feature(feature)
    assert event is not None
    assert event.magnitude == 7.8
    assert "tsunami-warning" in event.tags
    assert "major" in event.tags


def test_usgs_parse_feature_low_magnitude_tags():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][2]
    event = client._parse_feature(feature)
    assert event is not None
    assert "minor" in event.tags


def test_usgs_parse_feature_missing_geometry():
    client = USGSClient()
    feature = {"type": "Feature", "id": "bad_feature", "properties": {}, "geometry": {"type": "Point", "coordinates": []}}
    event = client._parse_feature(feature)
    assert event is None


def test_usgs_parse_feature_missing_id():
    client = USGSClient()
    feature = {
        "type": "Feature",
        "properties": {"mag": 5.0},
        "geometry": {"type": "Point", "coordinates": [0.0, 0.0, 10.0]},
    }
    event = client._parse_feature(feature)
    assert event is None


def test_usgs_confidence_reviewed_high():
    client = USGSClient()
    props = {"status": "reviewed", "nst": 20, "gap": 60}
    confidence = client._compute_confidence(props)
    assert confidence >= 0.8


def test_usgs_confidence_automatic_lower():
    client = USGSClient()
    props_reviewed = {"status": "reviewed", "nst": 20, "gap": 60}
    props_auto = {"status": "automatic", "nst": 5, "gap": 200}
    conf_reviewed = client._compute_confidence(props_reviewed)
    conf_auto = client._compute_confidence(props_auto)
    assert conf_reviewed > conf_auto


def test_usgs_confidence_capped_at_one():
    client = USGSClient()
    props = {"status": "reviewed", "nst": 100, "gap": 20}
    confidence = client._compute_confidence(props)
    assert confidence <= 1.0


def test_usgs_title_format():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][0]
    event = client._parse_feature(feature)
    assert "M6.5" in event.title
    assert "Earthquake" in event.title


def test_usgs_description_contains_depth():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][0]
    event = client._parse_feature(feature)
    assert "35.0" in event.description or "km" in event.description


def test_usgs_tags_include_earthquake():
    client = USGSClient()
    feature = SAMPLE_USGS_RESPONSE["features"][0]
    event = client._parse_feature(feature)
    assert "earthquake" in event.tags


@pytest.mark.asyncio
async def test_usgs_circuit_breaker_blocks_requests():
    client = USGSClient()
    client._circuit_breaker._is_open = True
    client._circuit_breaker._last_failure_time = datetime.utcnow()

    async with client:
        with pytest.raises(RuntimeError, match="circuit breaker"):
            await client.fetch_recent_earthquakes()


@pytest.mark.asyncio
async def test_usgs_fetch_handles_http_error():
    with patch("httpx.AsyncClient.get") as mock_get:
        import httpx
        mock_response = MagicMock()
        mock_response.status_code = 503
        mock_get.side_effect = httpx.HTTPStatusError(
            "Service Unavailable",
            request=MagicMock(),
            response=mock_response,
        )

        client = USGSClient()
        async with client:
            with pytest.raises(httpx.HTTPStatusError):
                await client.fetch_recent_earthquakes()

        assert client._circuit_breaker._failure_count >= 1
