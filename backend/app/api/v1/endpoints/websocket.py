import asyncio
import contextlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.api.v1.endpoints.auth import resolve_user
from app.api.v1.endpoints.events import _event_to_list_schema
from app.core.config import settings
from app.core.logging import get_logger
from app.infrastructure.database.models.orm_models import SeverityScoreModel
from app.infrastructure.database.repositories.crisis_event_repository import CrisisEventRepository
from app.infrastructure.database.session import get_session_factory
from app.monitoring.metrics import WEBSOCKET_CONNECTIONS_ACTIVE, WEBSOCKET_MESSAGES_SENT

router = APIRouter(tags=["WebSocket"])
logger = get_logger(__name__)

POLL_INTERVAL_SECONDS = 10
POLL_OVERLAP_SECONDS = 30
MAX_TRACKED_EVENT_IDS = 2000
AUTH_TIMEOUT_SECONDS = 10
WS_POLICY_VIOLATION = 1008
WS_TRY_AGAIN_LATER = 1013


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


class ConnectionManager:
    def __init__(self):
        self._active: set[WebSocket] = set()

    def register(self, websocket: WebSocket) -> bool:
        if len(self._active) >= settings.MAX_WEBSOCKET_CONNECTIONS:
            return False
        self._active.add(websocket)
        WEBSOCKET_CONNECTIONS_ACTIVE.set(len(self._active))
        logger.info("ws_client_connected", total=len(self._active))
        return True

    def disconnect(self, websocket: WebSocket) -> None:
        self._active.discard(websocket)
        WEBSOCKET_CONNECTIONS_ACTIVE.set(len(self._active))
        logger.info("ws_client_disconnected", total=len(self._active))

    async def send_personal(self, websocket: WebSocket, message: dict[str, Any]) -> bool:
        try:
            await websocket.send_text(json.dumps(message, default=str))
        except Exception as exc:
            logger.warning("ws_send_failed", error=str(exc))
            return False
        WEBSOCKET_MESSAGES_SENT.labels(message_type=str(message.get("type", "unknown"))).inc()
        return True

    @property
    def connection_count(self) -> int:
        return len(self._active)


manager = ConnectionManager()


async def _fetch_recent_events(limit: int = 20) -> list[dict[str, Any]]:
    factory = get_session_factory()
    async with factory() as session:
        repo = CrisisEventRepository(session)
        events, _ = await repo.list_events(page=1, page_size=limit, sort_by="ingested_at")
        return [_event_to_list_schema(event) for event in events]


async def _fetch_new_events(since: datetime, limit: int = 100) -> list[dict[str, Any]]:
    from app.infrastructure.database.models.orm_models import EventModel

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(EventModel.id)
            .where(EventModel.ingested_at > since)
            .order_by(EventModel.ingested_at.asc())
            .limit(limit)
        )
        ids = [row[0] for row in result]
        repo = CrisisEventRepository(session)
        output = []
        for event_id in ids:
            event = await repo.get_by_id(event_id)
            if event is not None:
                output.append(_event_to_list_schema(event))
        return output


async def _fetch_severity_updates(since: datetime, limit: int = 100) -> list[dict[str, Any]]:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(SeverityScoreModel)
            .where(SeverityScoreModel.computed_at > since)
            .order_by(SeverityScoreModel.computed_at.asc())
            .limit(limit)
        )
        return [
            {
                "event_id": str(score.event_id),
                "severity": {
                    "id": str(score.id),
                    "score": score.score,
                    "confidence_lower": score.confidence_lower,
                    "confidence_upper": score.confidence_upper,
                    "severity_level": score.severity_level,
                    "feature_contributions": score.feature_contributions or {},
                    "model_version": score.model_version,
                    "computed_at": score.computed_at.isoformat(),
                    "explanation": score.explanation or {},
                },
            }
            for score in result.scalars().all()
        ]


async def _poll_updates(websocket: WebSocket, known_event_ids: list[str] | None = None) -> None:
    last_event_check = datetime.now(UTC)
    last_score_check = last_event_check
    overlap = timedelta(seconds=POLL_OVERLAP_SECONDS)
    sent_event_ids: dict[str, None] = dict.fromkeys(known_event_ids or [])
    while True:
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
        try:
            event_check_started = datetime.now(UTC)
            new_events = await _fetch_new_events(last_event_check - overlap)
            last_event_check = event_check_started
            for event in new_events:
                if event["id"] in sent_event_ids:
                    continue
                sent_event_ids[event["id"]] = None
                if len(sent_event_ids) > MAX_TRACKED_EVENT_IDS:
                    sent_event_ids.pop(next(iter(sent_event_ids)))
                await manager.send_personal(
                    websocket, {"type": "new_event", "event": event, "timestamp": _now_iso()}
                )

            score_check_started = datetime.now(UTC)
            updates = await _fetch_severity_updates(last_score_check - overlap)
            last_score_check = score_check_started
            for update in updates:
                await manager.send_personal(
                    websocket,
                    {
                        "type": "severity_update",
                        "event_id": update["event_id"],
                        "severity": update["severity"],
                        "timestamp": _now_iso(),
                    },
                )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("ws_poll_failed", error=str(exc))


async def _heartbeat(websocket: WebSocket) -> None:
    while True:
        await asyncio.sleep(settings.WEBSOCKET_HEARTBEAT_INTERVAL)
        delivered = await manager.send_personal(
            websocket,
            {
                "type": "heartbeat",
                "timestamp": _now_iso(),
                "connection_count": manager.connection_count,
            },
        )
        if not delivered:
            break


async def _authenticate(websocket: WebSocket) -> dict[str, str] | None:
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT_SECONDS)
        message = json.loads(raw)
    except (TimeoutError, json.JSONDecodeError, WebSocketDisconnect):
        return None
    if not isinstance(message, dict) or message.get("type") != "auth":
        return None
    token = message.get("token")
    api_key = message.get("api_key")
    return resolve_user(
        token if isinstance(token, str) else None,
        api_key if isinstance(api_key, str) else None,
    )


@router.websocket("/ws/events")
async def events_websocket(websocket: WebSocket):
    await websocket.accept()
    user = await _authenticate(websocket)
    if user is None:
        await websocket.close(code=WS_POLICY_VIOLATION)
        return
    if not manager.register(websocket):
        await websocket.close(code=WS_TRY_AGAIN_LATER)
        return

    background: list[asyncio.Task] = []
    try:
        recent = await _fetch_recent_events(20)
        await manager.send_personal(
            websocket,
            {
                "type": "initial_state",
                "events": recent,
                "timestamp": _now_iso(),
                "connection_count": manager.connection_count,
            },
        )

        background.append(asyncio.create_task(_heartbeat(websocket)))
        background.append(
            asyncio.create_task(_poll_updates(websocket, [event["id"] for event in recent]))
        )

        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(msg, dict):
                continue
            msg_type = msg.get("type", "")

            if msg_type == "subscribe_filter":
                await manager.send_personal(
                    websocket,
                    {
                        "type": "subscription_ack",
                        "filter": msg.get("filter", {}),
                        "timestamp": _now_iso(),
                    },
                )
            elif msg_type == "ping":
                await manager.send_personal(websocket, {"type": "pong", "timestamp": _now_iso()})
            elif msg_type == "request_refresh":
                events = await _fetch_recent_events(20)
                await manager.send_personal(
                    websocket, {"type": "refresh", "events": events, "timestamp": _now_iso()}
                )

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.error("ws_error", error=str(exc))
    finally:
        manager.disconnect(websocket)
        for task in background:
            task.cancel()
        for task in background:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
