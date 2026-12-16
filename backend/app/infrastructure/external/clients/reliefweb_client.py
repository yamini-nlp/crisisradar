import contextlib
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

RELIEFWEB_TYPE_MAP: dict[str, EventType] = {
    "Earthquake": EventType.EARTHQUAKE,
    "Flood": EventType.FLOOD,
    "Tropical Cyclone": EventType.HURRICANE,
    "Fire": EventType.WILDFIRE,
    "Tsunami": EventType.TSUNAMI,
    "Volcano": EventType.VOLCANIC,
    "Drought": EventType.DROUGHT,
    "Landslide": EventType.LANDSLIDE,
    "Epidemic": EventType.EPIDEMIC,
    "Conflict": EventType.CONFLICT,
    "Other": EventType.UNKNOWN,
}


class ReliefWebClient:
    def __init__(self):
        self._base_url = settings.RELIEFWEB_API_URL
        self._http_client: httpx.AsyncClient | None = None

    async def __aenter__(self):
        self._http_client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={"User-Agent": "CrisisRadar/1.0 (crisis monitoring platform)"},
        )
        return self

    async def __aexit__(self, *args):
        if self._http_client:
            await self._http_client.aclose()

    async def fetch_disasters(
        self,
        limit: int = 100,
        offset: int = 0,
        start_date: datetime | None = None,
    ) -> list[CrisisEvent]:
        if start_date is None:
            start_date = datetime.utcnow() - timedelta(hours=24)

        payload = {
            "appname": "crisisradar",
            "limit": limit,
            "offset": offset,
            "fields": {
                "include": [
                    "id",
                    "name",
                    "status",
                    "date",
                    "type",
                    "country",
                    "glide",
                    "url",
                    "description",
                    "primary_type",
                ],
            },
            "filter": {
                "operator": "AND",
                "conditions": [
                    {
                        "field": "date.created",
                        "value": {
                            "from": start_date.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        },
                    },
                ],
            },
            "sort": ["date.created:desc"],
        }

        try:
            response = await self._http_client.post(f"{self._base_url}/disasters", json=payload)
            response.raise_for_status()
            data = response.json()
            events = self._parse_disasters(data)
            logger.info("reliefweb_fetch_success", count=len(events))
            return events
        except httpx.HTTPStatusError as exc:
            logger.error("reliefweb_http_error", status_code=exc.response.status_code)
            raise
        except Exception as exc:
            logger.error("reliefweb_error", error=str(exc))
            raise

    def _parse_disasters(self, data: dict[str, Any]) -> list[CrisisEvent]:
        events = []
        for item in data.get("data", []):
            try:
                event = self._parse_disaster(item)
                if event:
                    events.append(event)
            except Exception as exc:
                logger.warning("reliefweb_parse_error", error=str(exc), item_id=item.get("id"))
        return events

    def _parse_disaster(self, item: dict[str, Any]) -> CrisisEvent | None:
        fields = item.get("fields", {})
        disaster_id = str(item.get("id", ""))
        name = fields.get("name", "")

        status_map = {
            "alert": EventStatus.ACTIVE,
            "ongoing": EventStatus.ACTIVE,
            "past": EventStatus.RESOLVED,
        }
        rw_status = fields.get("status", "ongoing")
        status = status_map.get(rw_status, EventStatus.MONITORING)

        primary_type = fields.get("primary_type", {})
        type_name = primary_type.get("name", "Other") if primary_type else "Other"
        event_type = RELIEFWEB_TYPE_MAP.get(type_name, EventType.UNKNOWN)

        date_info = fields.get("date", {})
        occurred_at = datetime.utcnow()
        if isinstance(date_info, dict):
            date_str = date_info.get("event") or date_info.get("created", "")
            if date_str:
                with contextlib.suppress(ValueError):
                    occurred_at = datetime.fromisoformat(date_str.replace("Z", "+00:00")).replace(
                        tzinfo=None
                    )

        countries = fields.get("country", [])
        country_code = ""
        location = None
        location_name = ""

        if countries:
            first_country = countries[0]
            country_code = first_country.get("iso3", "")[:10]
            location_name = first_country.get("name", "")
            lat = first_country.get("location", {}).get("lat")
            lon = first_country.get("location", {}).get("lon")
            if lat and lon:
                location = GeoPoint(latitude=float(lat), longitude=float(lon))

        if not location and countries:
            location = self._country_to_centroid(country_code)

        affected_pop = None
        displaced = None
        casualties = None

        glide = fields.get("glide", "")

        return CrisisEvent(
            external_id=disaster_id,
            source=IngestionSource.RELIEFWEB,
            event_type=event_type,
            status=status,
            title=name,
            description=self._truncate(fields.get("description", ""), 2000),
            location=location,
            location_name=location_name,
            country_code=country_code,
            affected_population=affected_pop,
            casualty_count=casualties,
            displacement_count=displaced,
            confidence_score=0.9,
            source_url=fields.get("url", ""),
            raw_data=fields,
            occurred_at=occurred_at,
            tags=[
                type_name.lower().replace(" ", "_"),
                event_type.value,
                "reliefweb",
                glide or "no-glide",
            ],
        )

    def _truncate(self, text: str, max_len: int) -> str:
        if len(text) <= max_len:
            return text
        return text[: max_len - 3] + "..."

    def _country_to_centroid(self, iso3: str) -> GeoPoint | None:
        centroids: dict[str, tuple] = {
            "USA": (37.09, -95.71),
            "GBR": (55.38, -3.44),
            "DEU": (51.17, 10.45),
            "FRA": (46.23, 2.21),
            "JPN": (36.20, 138.25),
            "CHN": (35.86, 104.19),
            "IND": (20.59, 78.96),
            "BRA": (-14.23, -51.93),
            "AUS": (-25.27, 133.77),
            "RUS": (61.52, 105.32),
            "TUR": (38.96, 35.24),
            "NGA": (9.08, 8.68),
            "PAK": (30.37, 69.35),
            "BGD": (23.68, 90.35),
            "PHL": (12.88, 121.77),
            "IDN": (-0.79, 113.92),
            "ETH": (9.14, 40.49),
            "SOM": (5.15, 46.20),
            "YEM": (15.55, 48.52),
            "SYR": (34.80, 38.99),
            "AFG": (33.93, 67.71),
            "HTI": (18.97, -72.29),
            "MOZ": (-18.67, 35.53),
            "ZWE": (-19.01, 29.15),
        }
        coords = centroids.get(iso3)
        if coords:
            return GeoPoint(latitude=coords[0], longitude=coords[1])
        return None
