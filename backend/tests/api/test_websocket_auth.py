import os
from unittest.mock import AsyncMock, patch

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.v1.endpoints.auth import create_access_token
from app.main import app


def _token() -> str:
    return create_access_token({"sub": os.environ["ADMIN_USERNAME"], "role": "admin"})


def test_websocket_rejects_connection_without_auth_message():
    with (
        patch("app.api.v1.endpoints.websocket.AUTH_TIMEOUT_SECONDS", 0.2),
        TestClient(app) as client,
        client.websocket_connect("/ws/events") as ws,
        pytest.raises(WebSocketDisconnect) as excinfo,
    ):
        ws.receive_json()
    assert excinfo.value.code == 1008


def test_websocket_rejects_invalid_token():
    with TestClient(app) as client, client.websocket_connect("/ws/events") as ws:
        ws.send_json({"type": "auth", "token": "garbage"})
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 1008


def test_websocket_rejects_non_auth_first_message():
    with TestClient(app) as client, client.websocket_connect("/ws/events") as ws:
        ws.send_json({"type": "ping"})
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 1008


def test_websocket_accepts_valid_token_and_sends_initial_state():
    with (
        patch(
            "app.api.v1.endpoints.websocket._fetch_recent_events",
            new=AsyncMock(return_value=[]),
        ),
        TestClient(app) as client,
        client.websocket_connect("/ws/events") as ws,
    ):
        ws.send_json({"type": "auth", "token": _token()})
        message = ws.receive_json()
        assert message["type"] == "initial_state"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_websocket_accepts_api_key():
    with (
        patch(
            "app.api.v1.endpoints.websocket._fetch_recent_events",
            new=AsyncMock(return_value=[]),
        ),
        TestClient(app) as client,
        client.websocket_connect("/ws/events") as ws,
    ):
        ws.send_json({"type": "auth", "api_key": os.environ["API_KEYS"]})
        assert ws.receive_json()["type"] == "initial_state"
