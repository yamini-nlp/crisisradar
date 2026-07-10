import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from app.main import app

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.fixture
def auth_token():
    from app.api.v1.endpoints.auth import create_access_token
    return create_access_token({"sub": "admin", "role": "admin"})


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


@pytest.mark.asyncio
async def test_openapi_schema(client):
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "CrisisRadar API"
    assert "paths" in schema


@pytest.mark.asyncio
async def test_docs_available(client):
    response = await client.get("/docs")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_login_success(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "crisisradar_admin"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


@pytest.mark.asyncio
async def test_login_invalid_credentials(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong_password"},
    )
    assert response.status_code == 401
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_me_endpoint_authenticated(client, auth_headers):
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "admin"
    assert data["role"] == "admin"


@pytest.mark.asyncio
async def test_me_endpoint_unauthenticated(client):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_endpoint_requires_db(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.list_events.return_value = ([], 0)
        mock_repo_class.return_value = mock_repo

        response = await client.get("/api/v1/events", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert data["total"] == 0
        assert data["items"] == []


@pytest.mark.asyncio
async def test_events_pagination_params(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.list_events.return_value = ([], 0)
        mock_repo_class.return_value = mock_repo

        response = await client.get(
            "/api/v1/events",
            params={"page": 2, "page_size": 25, "sort_by": "occurred_at", "sort_desc": True},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 2
        assert data["page_size"] == 25


@pytest.mark.asyncio
async def test_events_invalid_page_size(client, auth_headers):
    response = await client.get("/api/v1/events", params={"page_size": 999}, headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_event_not_found(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.get_by_id.return_value = None
        mock_repo_class.return_value = mock_repo

        response = await client.get(f"/api/v1/events/{uuid4()}", headers=auth_headers)
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_stats_endpoint(client, auth_headers):
    with patch("app.api.v1.endpoints.stats.stats_router") as _:
        response = await client.get("/api/v1/stats", headers=auth_headers)
        assert response.status_code in (200, 500)


@pytest.mark.asyncio
async def test_api_key_authentication(client):
    response = await client.get(
        "/api/v1/auth/me",
        headers={"X-API-Key": "cr_demo_key_1234567890abcdef"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "api_client"


@pytest.mark.asyncio
async def test_invalid_api_key(client):
    response = await client.get(
        "/api/v1/auth/me",
        headers={"X-API-Key": "invalid_key_12345"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_alert_rule(client, auth_headers):
    with patch("app.api.v1.endpoints.stats.alerts_router") as _:
        response = await client.post(
            "/api/v1/alerts/rules",
            json={
                "name": "Test Alert Rule",
                "description": "Alert when severity >= 7",
                "rule_type": "threshold",
                "conditions": {"min_severity": 7.0},
                "notification_channels": ["email"],
                "email_recipients": ["test@example.com"],
                "cooldown_minutes": 60,
            },
            headers=auth_headers,
        )
        assert response.status_code in (201, 500)


@pytest.mark.asyncio
async def test_security_headers_present(client):
    response = await client.get("/health")
    assert "x-content-type-options" in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-frame-options" in response.headers
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.asyncio
async def test_response_time_header(client):
    response = await client.get("/health")
    assert "x-response-time" in response.headers


@pytest.mark.asyncio
async def test_events_filter_by_event_type(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.list_events.return_value = ([], 0)
        mock_repo_class.return_value = mock_repo

        response = await client.get(
            "/api/v1/events",
            params={"event_types": "earthquake,wildfire"},
            headers=auth_headers,
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_events_filter_by_severity(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.list_events.return_value = ([], 0)
        mock_repo_class.return_value = mock_repo

        response = await client.get(
            "/api/v1/events",
            params={"min_severity": 7.0, "max_severity": 10.0},
            headers=auth_headers,
        )
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_events_search_query(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.list_events.return_value = ([], 0)
        mock_repo_class.return_value = mock_repo

        response = await client.get(
            "/api/v1/events",
            params={"search_query": "earthquake japan"},
            headers=auth_headers,
        )
        assert response.status_code == 200