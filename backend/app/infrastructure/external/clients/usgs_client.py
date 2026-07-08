from datetime import datetime, timedelta
from typing import Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    CrisisEvent,
    EventStatus,
    EventType,
    GeoPoint,
    IngestionSource,
)

logger = get_logger(__name__)

CIRCUIT_OPEN_EXCEPTION_MSG = "USGS circuit breaker is open"


class CircuitBreaker:
    def __init__(self, failure_threshold: int, timeout_seconds: int):
        self._failure_threshold = failure_threshold
        self._timeout_seconds = timeout_seconds
        self._failure_count = 0
        self._last_failure_time: datetime | None = None
        self._is_open = False

    @property
    def is_open(self) -> bool:
        if self._is_open and self._last_failure_time:
            elapsed = (datetime.utcnow() - self._last_failure_time).total_seconds()
            if elapsed > self._timeout_seconds:
                self._is_open = False
                self._failure_count = 0
                logger.info("circuit_breaker_half_open", source="usgs")
        return self._is_open

    def record_success(self) -> None:
        self._failure_count = 0
        self._is_open = False

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = datetime.utcnow()
        if self._failure_count >= self._failure_threshold:
            self._is_open = True
            logger.warning("circuit_breaker_opened", source="usgs", failures=self._failure_count)


class USGSClient:
    def __init__(self):
        self._base_url = settings.USGS_API_URL
        self._circuit_breaker = CircuitBreaker(
            failure_threshold=settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD,
            timeout_seconds=settings.CIRCUIT_BREAKER_TIMEOUT_SECONDS,
        )
        self._http_client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._http_client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        return self

    async def __aexit__(self, *args):
        if self._http_client:
            await self._http_client.aclose()

    async def fetch_recent_earthquakes(
        self,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        min_magnitude: float = 2.5,
        max_results: int = 2000,
    ) -> list[CrisisEvent]:
        if self._circuit_breaker.is_open:
            logger.warning("usgs_circuit_open_skipping")
            raise RuntimeError(CIRCUIT_OPEN_EXCEPTION_MSG)

        if start_time is None:
            start_time = datetime.utcnow() - timedelta(hours=1)
        if end_time is None:
            end_time = datetime.utcnow()

        params = {
            "format": "geojson",
            "starttime": start_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "endtime": end_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "minmagnitude": min_magnitude,
            "limit": max_results,
            "orderby": "time",
        }

        start_ts = datetime.utcnow()
        try:
            response = await self._http_client.get(f"{self._base_url}/query", params=params)
            response.raise_for_status()
            elapsed_ms = (datetime.utcnow() - start_ts).total_seconds() * 1000
            self._circuit_breaker.record_success()
            logger.info("usgs_fetch_success", elapsed_ms=elapsed_ms)
            data = response.json()
            return self._parse_geojson(data)
        except httpx.HTTPStatusError as exc:
            self._circuit_breaker.record_failure()
            logger.error("usgs_http_error", status_code=exc.response.status_code, error=str(exc))
            raise
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            self._circuit_breaker.record_failure()
            logger.error("usgs_connection_error", error=str(exc))
            raise
        except Exception as exc:
            self._circuit_breaker.record_failure()
            logger.error("usgs_unexpected_error", error=str(exc))
            raise

    def _parse_geojson(self, data: dict[str, Any]) -> list[CrisisEvent]:
        events = []
        features = data.get("features", [])
        for feature in features:
            try:
                event = self._parse_feature(feature)
                if event is not None:
                    events.append(event)
            except Exception as exc:
                logger.warning(
                    "usgs_parse_feature_error",
                    error=str(exc),
                    feature_id=feature.get("id", "unknown"),
                )
        logger.info("usgs_parsed_events", count=len(events), total_features=len(features))
        return events

    def _parse_feature(self, feature: dict[str, Any]) -> CrisisEvent | None:
        properties = feature.get("properties", {})
        geometry = feature.get("geometry", {})

        if not properties or not geometry:
            return None

        coordinates = geometry.get("coordinates", [])
        if len(coordinates) < 2:
            return None

        longitude, latitude = coordinates[0], coordinates[1]
        altitude = coordinates[2] if len(coordinates) > 2 else None

        external_id = feature.get("id", "")
        if not external_id:
            return None

        mag = properties.get("mag")
        place = properties.get("place", "")
        time_ms = properties.get("time", 0)
        occurred_at = datetime.utcfromtimestamp(time_ms / 1000) if time_ms else datetime.utcnow()

        status_map = {
            "automatic": EventStatus.MONITORING,
            "reviewed": EventStatus.ACTIVE,
            "deleted": EventStatus.ARCHIVED,
        }
        usgs_status = properties.get("status", "automatic")
        status = status_map.get(usgs_status, EventStatus.MONITORING)

        properties.get("alert")
        depth_km = abs(altitude) if altitude is not None else None

        confidence = self._compute_confidence(properties)

        return CrisisEvent(
            external_id=external_id,
            source=IngestionSource.USGS,
            event_type=EventType.EARTHQUAKE,
            status=status,
            title=f"M{mag:.1f} Earthquake - {place}" if mag else f"Earthquake - {place}",
            description=self._build_description(properties, depth_km),
            location=GeoPoint(
                latitude=latitude,
                longitude=longitude,
                altitude_meters=depth_km * 1000 if depth_km else None,
            ),
            location_name=place,
            country_code=self._extract_country(place),
            magnitude=mag,
            magnitude_unit="Richter",
            confidence_score=confidence,
            source_url=properties.get("url", ""),
            raw_data={"properties": properties, "geometry": geometry},
            occurred_at=occurred_at,
            tags=self._extract_tags(properties, mag),
        )

    def _compute_confidence(self, properties: dict[str, Any]) -> float:
        score = 0.5
        if properties.get("status") == "reviewed":
            score += 0.3
        if properties.get("nst", 0) > 10:
            score += 0.1
        if properties.get("gap", 360) < 90:
            score += 0.1
        return min(score, 1.0)

    def _build_description(self, properties: dict[str, Any], depth_km: float | None) -> str:
        parts = []
        if properties.get("mag"):
            parts.append(f"Magnitude {properties['mag']:.1f} earthquake")
        if depth_km:
            parts.append(f"at a depth of {depth_km:.1f} km")
        if properties.get("place"):
            parts.append(f"near {properties['place']}")
        felt = properties.get("felt")
        if felt:
            parts.append(f"Felt by {felt} people")
        return ". ".join(parts) + "." if parts else ""

    def _extract_country(self, place: str) -> str:
        if not place:
            return ""
        parts = place.split(",")
        if len(parts) > 1:
            return parts[-1].strip()[:10]
        return ""

    def _extract_tags(self, properties: dict[str, Any], mag: float | None) -> list[str]:
        tags = ["earthquake", "seismic"]
        if mag:
            if mag >= 7.0:
                tags.append("major")
            elif mag >= 5.0:
                tags.append("moderate")
            else:
                tags.append("minor")
        alert = properties.get("alert")
        if alert:
            tags.append(f"alert-{alert}")
        if properties.get("tsunami") == 1:
            tags.append("tsunami-warning")
        return tags
