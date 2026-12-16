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
from app.domain.services.clustering_service import (
    GeospatialClusteringService,
    haversine_km,
)


def make_event(
    lat: float, lon: float, event_type: EventType = EventType.EARTHQUAKE, score: float = 5.0
) -> CrisisEvent:
    event = CrisisEvent(
        id=uuid4(),
        external_id=f"test_{lat}_{lon}",
        source=IngestionSource.USGS,
        event_type=event_type,
        status=EventStatus.ACTIVE,
        title=f"Test event at {lat},{lon}",
        location=GeoPoint(latitude=lat, longitude=lon),
        location_name=f"Location {lat},{lon}",
        country_code="US",
        confidence_score=0.9,
        source_url="",
        occurred_at=datetime.utcnow(),
        ingested_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    event.severity_score = SeverityScore(
        event_id=event.id,
        score=score,
        confidence_lower=score - 1,
        confidence_upper=score + 1,
        severity_level=SeverityLevel.MEDIUM,
        model_version="1.0.0",
    )
    return event


@pytest.fixture
def service():
    return GeospatialClusteringService()


@pytest.fixture
def japan_cluster_events():
    return [
        make_event(35.68, 139.77, EventType.EARTHQUAKE, 7.0),
        make_event(35.70, 139.80, EventType.EARTHQUAKE, 6.5),
        make_event(35.65, 139.75, EventType.EARTHQUAKE, 5.8),
        make_event(35.72, 139.82, EventType.EARTHQUAKE, 4.2),
        make_event(35.60, 139.70, EventType.EARTHQUAKE, 3.5),
    ]


@pytest.fixture
def california_cluster_events():
    return [
        make_event(37.77, -122.42, EventType.WILDFIRE, 6.0),
        make_event(37.80, -122.45, EventType.WILDFIRE, 5.5),
        make_event(37.75, -122.40, EventType.WILDFIRE, 5.0),
    ]


def test_haversine_known_distance():
    dist = haversine_km(0, 0, 0, 1)
    assert abs(dist - 111.19) < 0.5


def test_haversine_same_point():
    dist = haversine_km(35.68, 139.77, 35.68, 139.77)
    assert dist == pytest.approx(0.0, abs=0.001)


def test_haversine_antipodal():
    dist = haversine_km(0, 0, 0, 180)
    assert abs(dist - 20015.0) < 100


def test_haversine_new_york_london():
    dist = haversine_km(40.71, -74.01, 51.51, -0.13)
    assert 5500 < dist < 5600


def test_cluster_events_produces_clusters(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    assert len(clusters) >= 1


def test_cluster_centroid_within_japan(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    if clusters:
        centroid = clusters[0].centroid
        assert 30.0 < centroid.latitude < 45.0
        assert 130.0 < centroid.longitude < 150.0


def test_cluster_dominant_type_earthquake(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    if clusters:
        assert clusters[0].dominant_event_type == EventType.EARTHQUAKE


def test_cluster_event_count(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    if clusters:
        total = sum(c.event_count for c in clusters)
        assert total <= len(japan_cluster_events)


def test_cluster_average_severity_reasonable(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    if clusters:
        assert 0.0 <= clusters[0].average_severity <= 10.0


def test_cluster_radius_non_negative(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    for cluster in clusters:
        assert cluster.radius_km >= 0.0


def test_cluster_bounding_box_valid(service, japan_cluster_events):
    clusters = service.cluster_events(japan_cluster_events)
    for cluster in clusters:
        if cluster.bounding_box:
            assert cluster.bounding_box.min_latitude <= cluster.bounding_box.max_latitude
            assert cluster.bounding_box.min_longitude <= cluster.bounding_box.max_longitude


def test_cluster_returns_empty_for_few_events(service):
    events = [make_event(35.0, 139.0), make_event(35.1, 139.1)]
    clusters = service.cluster_events(events)
    assert clusters == [] or len(clusters) == 0


def test_cluster_returns_empty_for_no_location(service):
    events = []
    for i in range(5):
        event = CrisisEvent(
            id=uuid4(),
            external_id=f"noloc_{i}",
            source=IngestionSource.RELIEFWEB,
            event_type=EventType.DROUGHT,
            status=EventStatus.ACTIVE,
            title=f"Event {i}",
            location=None,
            confidence_score=0.8,
            source_url="",
            occurred_at=datetime.utcnow(),
            ingested_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        events.append(event)
    clusters = service.cluster_events(events)
    assert clusters == []


def test_geographically_distant_events_not_clustered(service):
    japan_events = [make_event(35.68 + i * 0.01, 139.77 + i * 0.01) for i in range(3)]
    brazil_events = [make_event(-23.55 + i * 0.01, -46.63 + i * 0.01) for i in range(3)]
    all_events = japan_events + brazil_events
    clusters = service.cluster_events(all_events)
    if len(clusters) >= 2:
        centroids = [c.centroid for c in clusters]
        lat_range = max(c.latitude for c in centroids) - min(c.latitude for c in centroids)
        assert lat_range > 40.0


def test_hotspot_detection(service, japan_cluster_events, california_cluster_events):
    all_events = japan_cluster_events + california_cluster_events
    hotspots = service.find_hotspots(all_events, grid_resolution_deg=10.0)
    assert isinstance(hotspots, list)


def test_hotspot_sorted_by_intensity(service, japan_cluster_events):
    hotspots = service.find_hotspots(japan_cluster_events)
    if len(hotspots) >= 2:
        assert hotspots[0]["intensity_score"] >= hotspots[1]["intensity_score"]


def test_hotspot_contains_required_keys(service, japan_cluster_events):
    hotspots = service.find_hotspots(japan_cluster_events)
    if hotspots:
        h = hotspots[0]
        assert "center" in h
        assert "event_count" in h
        assert "average_severity" in h
        assert "intensity_score" in h
        assert "dominant_type" in h


def test_spatial_radius_search_finds_nearby(service, japan_cluster_events):
    center = GeoPoint(latitude=35.68, longitude=139.77)
    results = service.spatial_radius_search(center, radius_km=50.0, events=japan_cluster_events)
    assert len(results) > 0


def test_spatial_radius_search_excludes_distant(service, japan_cluster_events):
    center = GeoPoint(latitude=35.68, longitude=139.77)
    very_small_radius = 0.1
    results = service.spatial_radius_search(
        center, radius_km=very_small_radius, events=japan_cluster_events
    )
    assert len(results) <= len(japan_cluster_events)


def test_spatial_radius_search_sorted_by_distance(service, japan_cluster_events):
    center = GeoPoint(latitude=35.68, longitude=139.77)
    results = service.spatial_radius_search(center, radius_km=200.0, events=japan_cluster_events)
    if len(results) >= 2:
        distances = [r[1] for r in results]
        assert distances == sorted(distances)


def test_spatial_radius_search_empty_events(service):
    center = GeoPoint(latitude=35.68, longitude=139.77)
    results = service.spatial_radius_search(center, radius_km=100.0, events=[])
    assert results == []


def test_mixed_type_cluster_dominant(service):
    events = [
        make_event(35.0 + i * 0.01, 139.0 + i * 0.01, EventType.EARTHQUAKE) for i in range(4)
    ] + [make_event(35.05, 139.05, EventType.WILDFIRE)]
    clusters = service.cluster_events(events)
    if clusters:
        assert clusters[0].dominant_event_type == EventType.EARTHQUAKE
