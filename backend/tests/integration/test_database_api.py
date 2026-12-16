import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core.config import settings
from app.domain.entities.crisis_event import CrisisEvent, EventType, GeoPoint, IngestionSource
from app.infrastructure.database.models.orm_models import (
    AlertModel,
    AlertRuleModel,
    DataQualityMetricModel,
    EventModel,
    SourceHealthModel,
)
from app.infrastructure.database.repositories.crisis_event_repository import CrisisEventRepository
from app.infrastructure.database.session import dispose_engine, get_db_session
from app.main import app
from app.monitoring.collector import refresh_db_metrics
from app.monitoring.metrics import (
    ACTIVE_EVENTS_GAUGE,
    DATA_QUALITY_SCORE,
    UNACKNOWLEDGED_ALERTS,
)

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="session")]

PREFIX = "itest-"


def _database_available() -> bool:
    dsn = str(settings.DATABASE_URL).replace("postgresql+asyncpg://", "postgresql://")

    async def probe() -> bool:
        try:
            connection = await asyncpg.connect(dsn, timeout=3)
            try:
                await connection.fetchval("SELECT to_regclass('public.events')")
            finally:
                await connection.close()
        except Exception:
            return False
        return True

    return asyncio.run(probe())


if not _database_available():
    pytestmark.append(pytest.mark.skip(reason="migrated PostgreSQL database not reachable"))


@pytest.fixture
def api_headers():
    return {"X-API-Key": os.environ["API_KEYS"]}


@pytest_asyncio.fixture(loop_scope="session")
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as c:
        yield c


async def _cleanup() -> None:
    async with get_db_session() as db:
        await db.execute(delete(AlertModel).where(AlertModel.title.like(f"{PREFIX}%")))
        await db.execute(delete(AlertRuleModel).where(AlertRuleModel.name.like(f"{PREFIX}%")))
        await db.execute(delete(EventModel).where(EventModel.external_id.like(f"{PREFIX}%")))
        await db.execute(
            delete(DataQualityMetricModel).where(DataQualityMetricModel.source.like(f"{PREFIX}%"))
        )


@pytest_asyncio.fixture(loop_scope="session", autouse=True)
async def clean_database():
    await _cleanup()
    yield
    await _cleanup()
    await dispose_engine()


def _event(suffix: str, occurred_at: datetime, event_type: EventType = EventType.EARTHQUAKE):
    return CrisisEvent(
        external_id=f"{PREFIX}{suffix}",
        source=IngestionSource.USGS,
        event_type=event_type,
        title=f"{PREFIX}{suffix}",
        location=GeoPoint(latitude=10.0, longitude=20.0),
        occurred_at=occurred_at,
        ingested_at=datetime.now(UTC),
    )


async def _insert(events: list[CrisisEvent]) -> None:
    async with get_db_session() as db:
        await CrisisEventRepository(db).bulk_upsert(events)


async def test_trends_zero_fills_and_flags_spike(client, api_headers):
    base = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
    events = []
    for day in range(1, 11):
        per_day = 40 if day == 5 else 2
        for i in range(per_day):
            events.append(_event(f"d{day}-{i}", base - timedelta(days=day, minutes=i)))
    await _insert(events)

    response = await client.get(
        "/api/v1/stats/trends",
        params={"interval": "day", "days": 12, "event_type": "earthquake"},
        headers=api_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["series"]) >= 12
    assert any(point["count"] == 0 for point in body["series"])
    assert body["total_events"] >= 40 + 9 * 2
    assert len(body["anomaly_periods"]) >= 1
    spike_day = (base - timedelta(days=5)).date().isoformat()
    assert any(period.startswith(spike_day) for period in body["anomaly_periods"])


async def test_stats_endpoint_reflects_inserted_events(client, api_headers):
    await _insert([_event("stat-1", datetime.now(UTC) - timedelta(hours=1))])
    response = await client.get("/api/v1/stats", headers=api_headers)
    assert response.status_code == 200
    assert response.json()["total_events"] >= 1


async def test_alert_rule_and_acknowledge_use_authenticated_identity(client, api_headers):
    created = await client.post(
        "/api/v1/alerts/rules",
        json={"name": f"{PREFIX}rule", "conditions": {"min_severity": 7}},
        headers=api_headers,
    )
    assert created.status_code == 201
    rule_id = uuid.UUID(created.json()["id"])

    async with get_db_session() as db:
        rule = (
            await db.execute(select(AlertRuleModel).where(AlertRuleModel.id == rule_id))
        ).scalar_one()
        assert rule.created_by == "api_client"
        alert = AlertModel(
            id=uuid.uuid4(),
            rule_id=rule_id,
            title=f"{PREFIX}alert",
            message="m",
            severity="high",
        )
        db.add(alert)
        alert_id = alert.id

    response = await client.patch(
        f"/api/v1/alerts/{alert_id}/acknowledge",
        params={"acknowledged_by": "spoofed"},
        headers=api_headers,
    )
    assert response.status_code == 200

    async with get_db_session() as db:
        stored = (
            await db.execute(select(AlertModel).where(AlertModel.id == alert_id))
        ).scalar_one()
        assert stored.acknowledged is True
        assert stored.acknowledged_by == "api_client"


async def test_acknowledge_unknown_alert_returns_404(client, api_headers):
    response = await client.patch(f"/api/v1/alerts/{uuid.uuid4()}/acknowledge", headers=api_headers)
    assert response.status_code == 404


async def test_metrics_collector_reflects_database(client):
    await _insert([_event("metric-1", datetime.now(UTC), EventType.FLOOD)])
    async with get_db_session() as db:
        rule = AlertRuleModel(id=uuid.uuid4(), name=f"{PREFIX}metric-rule", conditions={})
        db.add(rule)
        await db.flush()
        db.add(
            AlertModel(
                id=uuid.uuid4(),
                rule_id=rule.id,
                title=f"{PREFIX}metric-alert",
                message="m",
                severity="critical",
            )
        )
        db.add(
            DataQualityMetricModel(
                id=uuid.uuid4(),
                source=f"{PREFIX}quality",
                completeness_score=0.5,
                freshness_score=0.6,
                consistency_score=0.7,
                validity_score=0.8,
                overall_score=0.65,
            )
        )
        health = (
            await db.execute(select(SourceHealthModel).where(SourceHealthModel.source == "usgs"))
        ).scalar_one_or_none()
        if health is None:
            db.add(SourceHealthModel(source="usgs"))

    await refresh_db_metrics()

    assert ACTIVE_EVENTS_GAUGE.labels(event_type="flood")._value.get() >= 1
    assert UNACKNOWLEDGED_ALERTS.labels(severity="critical")._value.get() >= 1
    assert (
        DATA_QUALITY_SCORE.labels(source=f"{PREFIX}quality", dimension="overall")._value.get()
        == 0.65
    )

    response = await client.get("/metrics")
    assert response.status_code == 200
    assert "crisisradar_active_events" in response.text
    assert (
        'endpoint="/health"' in response.text or "crisisradar_http_requests_total" in response.text
    )
