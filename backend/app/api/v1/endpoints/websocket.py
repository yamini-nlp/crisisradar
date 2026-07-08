import asyncio
import contextlib
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.config import settings
from app.core.logging import get_logger
from app.infrastructure.database.models.orm_models import EventModel
from app.infrastructure.database.session import get_session_factory

router = APIRouter(tags=["WebSocket"])
logger = get_logger(__name__)


class ConnectionManager:
    def __init__(self):
        self._active: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._active.add(websocket)
        logger.info("ws_client_connected", total=len(self._active))

    def disconnect(self, websocket: WebSocket) -> None:
        self._active.discard(websocket)
        logger.info("ws_client_disconnected", total=len(self._active))

    async def broadcast(self, message: dict[str, Any]) -> None:
        if not self._active:
            return
        payload = json.dumps(message, default=str)
        dead: set[WebSocket] = set()
        for ws in list(self._active):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self._active.discard(ws)

    async def send_personal(self, websocket: WebSocket, message: dict[str, Any]) -> None:
        try:
            await websocket.send_text(json.dumps(message, default=str))
        except Exception as exc:
            logger.warning("ws_send_failed", error=str(exc))

    @property
    def connection_count(self) -> int:
        return len(self._active)


manager = ConnectionManager()


async def _fetch_recent_events(limit: int = 20) -> list:
    factory = get_session_factory()
    async with factory() as session:
        from sqlalchemy.orm import joinedload

        result = await session.execute(
            select(EventModel)
            .options(joinedload(EventModel.severity_score))
            .order_by(EventModel.ingested_at.desc())
            .limit(limit)
        )
        events = result.unique().scalars().all()
        output = []
        for e in events:
            location = None
            if e.location:
                from geoalchemy2.shape import to_shape

                shape = to_shape(e.location)
                location = {"latitude": shape.y, "longitude": shape.x}
            severity = None
            if e.severity_score:
                severity = {
                    "score": e.severity_score.score,
                    "severity_level": e.severity_score.severity_level,
                }
            output.append(
                {
                    "id": str(e.id),
                    "event_type": e.event_type,
                    "title": e.title,
                    "location": location,
                    "location_name": e.location_name,
                    "country_code": e.country_code,
                    "status": e.status,
                    "source": e.source,
                    "occurred_at": e.occurred_at.isoformat(),
                    "ingested_at": e.ingested_at.isoformat(),
                    "severity": severity,
                    "magnitude": e.magnitude,
                    "tags": list(e.tags or []),
                }
            )
        return output


@router.websocket("/ws/events")
async def events_websocket(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        recent = await _fetch_recent_events(20)
        await manager.send_personal(
            websocket,
            {
                "type": "initial_state",
                "events": recent,
                "timestamp": datetime.utcnow().isoformat(),
                "connection_count": manager.connection_count,
            },
        )

        heartbeat_task = asyncio.create_task(_heartbeat(websocket))

        while True:
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                msg = json.loads(raw)
                msg_type = msg.get("type", "")

                if msg_type == "subscribe_filter":
                    await manager.send_personal(
                        websocket,
                        {
                            "type": "subscription_ack",
                            "filter": msg.get("filter", {}),
                            "timestamp": datetime.utcnow().isoformat(),
                        },
                    )
                elif msg_type == "ping":
                    await manager.send_personal(
                        websocket,
                        {
                            "type": "pong",
                            "timestamp": datetime.utcnow().isoformat(),
                        },
                    )
                elif msg_type == "request_refresh":
                    events = await _fetch_recent_events(20)
                    await manager.send_personal(
                        websocket,
                        {
                            "type": "refresh",
                            "events": events,
                            "timestamp": datetime.utcnow().isoformat(),
                        },
                    )

            except TimeoutError:
                await manager.send_personal(
                    websocket,
                    {
                        "type": "heartbeat",
                        "timestamp": datetime.utcnow().isoformat(),
                        "connection_count": manager.connection_count,
                    },
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as exc:
        logger.error("ws_error", error=str(exc))
        manager.disconnect(websocket)
    finally:
        with contextlib.suppress(Exception):
            heartbeat_task.cancel()


async def _heartbeat(websocket: WebSocket) -> None:
    while True:
        await asyncio.sleep(settings.WEBSOCKET_HEARTBEAT_INTERVAL)
        try:
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "heartbeat",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )
            )
        except Exception:
            break


async def broadcast_new_event(event_data: dict[str, Any]) -> None:
    await manager.broadcast(
        {
            "type": "new_event",
            "event": event_data,
            "timestamp": datetime.utcnow().isoformat(),
        }
    )


async def broadcast_severity_update(event_id: str, severity: dict[str, Any]) -> None:
    await manager.broadcast(
        {
            "type": "severity_update",
            "event_id": event_id,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat(),
        }
    )


async def broadcast_alert(alert_data: dict[str, Any]) -> None:
    await manager.broadcast(
        {
            "type": "alert",
            "alert": alert_data,
            "timestamp": datetime.utcnow().isoformat(),
        }
    )
