from typing import Any
from uuid import uuid4

import numpy as np

from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    BoundingBox,
    CrisisCluster,
    CrisisEvent,
    EventType,
    GeoPoint,
)

logger = get_logger(__name__)

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_r, lon1_r = np.radians(lat1), np.radians(lon1)
    lat2_r, lon2_r = np.radians(lat2), np.radians(lon2)
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1_r) * np.cos(lat2_r) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


class GeospatialClusteringService:
    def __init__(self):
        self._min_cluster_size = 3
        self._max_cluster_radius_km = 500.0
        self._hdbscan_min_events = 20

    def _coordinates_to_array(self, events: list[CrisisEvent]) -> np.ndarray:
        coords = []
        for event in events:
            if event.location:
                coords.append([event.location.latitude, event.location.longitude])
            else:
                coords.append([0.0, 0.0])
        return np.array(coords)

    def _compute_centroid(self, lats: list[float], lons: list[float]) -> GeoPoint:
        lat_rad = np.radians(lats)
        lon_rad = np.radians(lons)
        x = np.mean(np.cos(lat_rad) * np.cos(lon_rad))
        y = np.mean(np.cos(lat_rad) * np.sin(lon_rad))
        z = np.mean(np.sin(lat_rad))
        lon_c = np.degrees(np.arctan2(y, x))
        lat_c = np.degrees(np.arctan2(z, np.sqrt(x**2 + y**2)))
        return GeoPoint(latitude=float(lat_c), longitude=float(lon_c))

    def _compute_radius(self, centroid: GeoPoint, events: list[CrisisEvent]) -> float:
        max_dist = 0.0
        for event in events:
            if event.location:
                dist = haversine_km(
                    centroid.latitude,
                    centroid.longitude,
                    event.location.latitude,
                    event.location.longitude,
                )
                max_dist = max(max_dist, dist)
        return max_dist

    def _compute_bounding_box(self, events: list[CrisisEvent]) -> BoundingBox | None:
        lats = [e.location.latitude for e in events if e.location]
        lons = [e.location.longitude for e in events if e.location]
        if not lats:
            return None
        return BoundingBox(
            min_latitude=float(min(lats)),
            min_longitude=float(min(lons)),
            max_latitude=float(max(lats)),
            max_longitude=float(max(lons)),
        )

    def _dominant_event_type(self, events: list[CrisisEvent]) -> EventType:
        type_counts: dict[EventType, int] = {}
        for event in events:
            type_counts[event.event_type] = type_counts.get(event.event_type, 0) + 1
        if not type_counts:
            return EventType.UNKNOWN
        return max(type_counts.items(), key=lambda x: x[1])[0]

    def _average_severity(self, events: list[CrisisEvent]) -> float:
        scores = [e.severity_score.score for e in events if e.severity_score]
        return float(np.mean(scores)) if scores else 0.0

    def cluster_events(self, events: list[CrisisEvent]) -> list[CrisisCluster]:
        if len(events) < self._min_cluster_size:
            return []

        events_with_location = [e for e in events if e.location]
        if len(events_with_location) < self._min_cluster_size:
            return []

        if len(events_with_location) < self._hdbscan_min_events:
            return self._dbscan_cluster(events_with_location)

        try:
            return self._hdbscan_cluster(events_with_location)
        except Exception as exc:
            logger.warning("hdbscan_failed_falling_back", error=str(exc))
            return self._dbscan_cluster(events_with_location)

    def _hdbscan_cluster(self, events: list[CrisisEvent]) -> list[CrisisCluster]:
        try:
            import hdbscan

            coords = np.radians(self._coordinates_to_array(events))
            clusterer = hdbscan.HDBSCAN(
                min_cluster_size=self._min_cluster_size,
                min_samples=2,
                metric="haversine",
                cluster_selection_epsilon=0.05,
            )
            labels = clusterer.fit_predict(coords)
        except ImportError:
            return self._dbscan_cluster(events)

        return self._build_clusters_from_labels(events, labels)

    def _dbscan_cluster(self, events: list[CrisisEvent]) -> list[CrisisCluster]:
        from sklearn.cluster import DBSCAN

        coords = np.radians(self._coordinates_to_array(events))
        eps_rad = 5.0 / EARTH_RADIUS_KM
        clusterer = DBSCAN(
            eps=eps_rad,
            min_samples=self._min_cluster_size,
            algorithm="ball_tree",
            metric="haversine",
        )
        labels = clusterer.fit_predict(coords)
        return self._build_clusters_from_labels(events, labels)

    def _build_clusters_from_labels(
        self, events: list[CrisisEvent], labels: np.ndarray
    ) -> list[CrisisCluster]:
        cluster_map: dict[int, list[CrisisEvent]] = {}
        for label, event in zip(labels, events, strict=False):
            if label == -1:
                continue
            cluster_map.setdefault(int(label), []).append(event)

        clusters = []
        for label, cluster_events in cluster_map.items():
            if len(cluster_events) < self._min_cluster_size:
                continue

            lats = [e.location.latitude for e in cluster_events if e.location]
            lons = [e.location.longitude for e in cluster_events if e.location]
            centroid = self._compute_centroid(lats, lons)
            radius = self._compute_radius(centroid, cluster_events)

            if radius > self._max_cluster_radius_km:
                continue

            cluster = CrisisCluster(
                id=uuid4(),
                cluster_label=label,
                centroid=centroid,
                event_ids=[e.id for e in cluster_events],
                event_count=len(cluster_events),
                radius_km=round(radius, 2),
                dominant_event_type=self._dominant_event_type(cluster_events),
                average_severity=round(self._average_severity(cluster_events), 3),
                bounding_box=self._compute_bounding_box(cluster_events),
            )
            clusters.append(cluster)

        logger.info("clustering_complete", n_clusters=len(clusters), n_events=len(events))
        return clusters

    def find_hotspots(
        self, events: list[CrisisEvent], grid_resolution_deg: float = 5.0
    ) -> list[dict[str, Any]]:
        if not events:
            return []

        hotspot_grid: dict[tuple[int, int], list[CrisisEvent]] = {}
        for event in events:
            if not event.location:
                continue
            lat_cell = int(event.location.latitude / grid_resolution_deg)
            lon_cell = int(event.location.longitude / grid_resolution_deg)
            key = (lat_cell, lon_cell)
            hotspot_grid.setdefault(key, []).append(event)

        hotspots = []
        for (lat_cell, lon_cell), cell_events in hotspot_grid.items():
            if len(cell_events) < 3:
                continue
            avg_severity = self._average_severity(cell_events)
            center_lat = (lat_cell + 0.5) * grid_resolution_deg
            center_lon = (lon_cell + 0.5) * grid_resolution_deg
            hotspots.append(
                {
                    "center": {"latitude": center_lat, "longitude": center_lon},
                    "event_count": len(cell_events),
                    "average_severity": round(avg_severity, 3),
                    "dominant_type": self._dominant_event_type(cell_events).value,
                    "event_ids": [str(e.id) for e in cell_events],
                    "intensity_score": round(len(cell_events) * avg_severity / 10.0, 3),
                }
            )

        return sorted(hotspots, key=lambda h: h["intensity_score"], reverse=True)

    def spatial_radius_search(
        self,
        center: GeoPoint,
        radius_km: float,
        events: list[CrisisEvent],
    ) -> list[tuple[CrisisEvent, float]]:
        results = []
        for event in events:
            if not event.location:
                continue
            dist = haversine_km(
                center.latitude,
                center.longitude,
                event.location.latitude,
                event.location.longitude,
            )
            if dist <= radius_km:
                results.append((event, round(dist, 2)))
        return sorted(results, key=lambda x: x[1])
        
