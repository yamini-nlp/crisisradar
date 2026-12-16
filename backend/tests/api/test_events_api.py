import os
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.fixture
def auth_token():
    from app.api.v1.endpoints.auth import create_access_token

    return create_access_token({"sub": os.environ["ADMIN_USERNAME"], "role": "admin"})


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as c:
        yield c


async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


async def test_openapi_schema(client):
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "CrisisRadar API"
    assert "paths" in schema


async def test_docs_available(client):
    response = await client.get("/docs")
    assert response.status_code == 200


async def test_login_success(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "username": os.environ["ADMIN_USERNAME"],
            "password": os.environ["ADMIN_PASSWORD"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


async def test_login_invalid_credentials(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": os.environ["ADMIN_USERNAME"], "password": "wrong_password"},
    )
    assert response.status_code == 401
    data = response.json()
    assert "detail" in data


async def test_me_endpoint_authenticated(client, auth_headers):
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == os.environ["ADMIN_USERNAME"]
    assert data["role"] == "admin"


async def test_me_endpoint_unauthenticated(client):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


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


async def test_events_invalid_page_size(client, auth_headers):
    response = await client.get("/api/v1/events", params={"page_size": 999}, headers=auth_headers)
    assert response.status_code == 422


async def test_event_not_found(client, auth_headers):
    with patch("app.api.v1.endpoints.events.CrisisEventRepository") as mock_repo_class:
        mock_repo = AsyncMock()
        mock_repo.get_by_id.return_value = None
        mock_repo_class.return_value = mock_repo

        response = await client.get(f"/api/v1/events/{uuid4()}", headers=auth_headers)
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


async def test_api_key_authentication(client):
    response = await client.get(
        "/api/v1/auth/me",
        headers={"X-API-Key": os.environ["API_KEYS"]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "api_client"


async def test_invalid_api_key(client):
    response = await client.get(
        "/api/v1/auth/me",
        headers={"X-API-Key": "invalid_key_12345"},
    )
    assert response.status_code == 401


PROTECTED_REQUESTS = [
    ("GET", "/api/v1/events"),
    ("GET", f"/api/v1/events/{uuid4()}"),
    ("GET", f"/api/v1/events/{uuid4()}/predictions"),
    ("GET", f"/api/v1/events/{uuid4()}/similar"),
    ("GET", "/api/v1/stats"),
    ("GET", "/api/v1/stats/trends"),
    ("GET", "/api/v1/clusters"),
    ("GET", "/api/v1/anomalies"),
    ("GET", "/api/v1/alerts"),
    ("POST", "/api/v1/alerts/rules"),
    ("PATCH", f"/api/v1/alerts/{uuid4()}/acknowledge"),
    ("GET", "/api/v1/models"),
    ("GET", "/api/v1/quality"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED_REQUESTS)
async def test_protected_routes_reject_anonymous(client, method, path):
    response = await client.request(method, path, json={} if method == "POST" else None)
    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), PROTECTED_REQUESTS)
async def test_protected_routes_reject_bad_token(client, method, path):
    response = await client.request(
        method, path, headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


async def test_token_for_unknown_user_rejected(client):
    from app.api.v1.endpoints.auth import create_access_token

    token = create_access_token({"sub": "ghost", "role": "admin"})
    response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


async def test_no_default_credentials_accepted(client):
    for username, password in (("admin", "crisisradar_admin"), ("analyst", "crisisradar_analyst")):
        response = await client.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        )
        assert response.status_code == 401


async def test_demo_api_key_rejected(client):
    response = await client.get(
        "/api/v1/auth/me", headers={"X-API-Key": "cr_demo_key_1234567890abcdef"}
    )
    assert response.status_code == 401


async def test_create_alert_rule_validation(client, auth_headers):
    response = await client.post(
        "/api/v1/alerts/rules",
        json={"name": "bad", "conditions": {"min_severity": 42}},
        headers=auth_headers,
    )
    assert response.status_code == 422


async def test_security_headers_present(client):
    response = await client.get("/health")
    assert "x-content-type-options" in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-frame-options" in response.headers
    assert response.headers["x-frame-options"] == "DENY"


async def test_response_time_header(client):
    response = await client.get("/health")
    assert "x-response-time" in response.headers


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
