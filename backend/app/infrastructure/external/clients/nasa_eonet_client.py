from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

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

EONET_CATEGORY_MAP: Dict[str, EventType] = {
    "drought": EventType.DROUGHT,
    "dustHaze": EventType.UNKNOWN,
    "earthquakes": EventType.EARTHQUAKE,
    "floods": EventType.FLOOD,
    "landslides": EventType.LANDSLIDE,
    "manmade": EventType.INDUSTRIAL,
    "seaLakeIce": EventType.UNKNOWN,
    "severeStorms": EventType.HURRICANE,
    "snow": EventType.UNKNOWN,
    "tempExtremes": EventType.UNKNOWN,
    "volcanoes": EventType.VOLCANIC,
    "waterColor": EventType.UNKNOWN,
    "wildfires": EventType.WILDFIRE,
}


class NASAEONETClient:
    def __init__(self):
        self._base_url = settings.NASA_EONET_API_URL
        self._http_client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._http_client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        return self

    async def __aexit__(self, *args):
        if self._http_client:
            await self._http_client.aclose()

    async def fetch_active_events(
        self,
        days: int = 1,
        status: str = "open",
        limit: int = 500,
    ) -> List[CrisisEvent]:
        params = {
            "days": days,
            "status": status,
            "limit": limit,
        }
        try:
            response = await self._http_client.get(f"{self._base_url}/events", params=params)
            response.raise_for_status()
            data = response.json()
            events = self._parse_events(data)
            logger.info("eonet_fetch_success", count=len(events))
            return events
        except httpx.HTTPStatusError as exc:
            logger.error("eonet_http_error", status_code=exc.response.status_code)
            raise
        except Exception as exc:
            logger.error("eonet_error", error=str(exc))
            raise

    def _parse_events(self, data: Dict[str, Any]) -> List[CrisisEvent]:
        events = []
        for item in data.get("events", []):
            try:
                event = self._parse_event(item)
                if event:
                    events.append(event)
            except Exception as exc:
                logger.warning("eonet_parse_error", error=str(exc), event_id=item.get("id"))
        return events

    def _parse_event(self, item: Dict[str, Any]) -> Optional[CrisisEvent]:
        event_id = item.get("id", "")
        title = item.get("title", "")
        categories = item.get("categories", [])
        geometries = item.get("geometry", [])

        if not geometries:
            return None

        category_id = categories[0].get("id", "") if categories else ""
        event_type = EONET_CATEGORY_MAP.get(category_id, EventType.UNKNOWN)

        latest_geometry = geometries[-1]
        coords = latest_geometry.get("coordinates", [])

        location = None
        if coords and latest_geometry.get("type") == "Point":
            location = GeoPoint(latitude=coords[1], longitude=coords[0])
        elif coords and latest_geometry.get("type") == "Polygon":
            flat_coords = coords[0] if coords else []
            if flat_coords:
                avg_lon = sum(c[0] for c in flat_coords) / len(flat_coords)
                avg_lat = sum(c[1] for c in flat_coords) / len(flat_coords)
                location = GeoPoint(latitude=avg_lat, longitude=avg_lon)

        date_str = latest_geometry.get("date", "")
        occurred_at = datetime.utcnow()
        if date_str:
            try:
                occurred_at = datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                pass

        eonet_status = item.get("closed")
        status = EventStatus.RESOLVED if eonet_status else EventStatus.ACTIVE

        sources = item.get("sources", [])
        source_url = sources[0].get("url", "") if sources else ""

        magnitude_val = latest_geometry.get("magnitudeValue")
        magnitude_unit = latest_geometry.get("magnitudeUnit", "")

        return CrisisEvent(
            external_id=event_id,
            source=IngestionSource.NASA_EONET,
            event_type=event_type,
            status=status,
            title=title,
            description=self._build_description(item, event_type),
            location=location,
            location_name=self._extract_location_name(item),
            magnitude=magnitude_val,
            magnitude_unit=magnitude_unit or "",
            confidence_score=0.85,
            source_url=source_url,
            raw_data=item,
            occurred_at=occurred_at,
            tags=[category_id, event_type.value, "nasa", "eonet"],
        )

    def _build_description(self, item: Dict[str, Any], event_type: EventType) -> str:
        title = item.get("title", "")
        categories = item.get("categories", [])
        cat_names = [c.get("title", "") for c in categories]
        cat_str = ", ".join(cat_names) if cat_names else event_type.value
        return f"{title}. Categorized as {cat_str} by NASA EONET."

    def _extract_location_name(self, item: Dict[str, Any]) -> str:
        title = item.get("title", "")
        geometries = item.get("geometry", [])
        if geometries:
            for geo in reversed(geometries):
                date = geo.get("date", "")
                if date:
                    return f"{title} ({date[:10]})"
        return title
