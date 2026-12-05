from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect

from backend.app.api.v1.common import as_uuid, page, parse_cursor
from backend.app.db import get_conn
from backend.app.repositories import events as events_repo
from backend.app.security import current_user, decode_token, require
from backend.app.services import bus
from backend.app.services.normalizer import VALID_LAYERS
from backend.app.services.realtime import hub

router = APIRouter(prefix="/events", tags=["events"])


@router.get("")
def list_events(source_layer: str | None = None, entity_id: str | None = None, event_type: str | None = None,
                since: datetime | None = None, min_severity: int | None = Query(None, ge=0, le=100),
                limit: int = Query(50, ge=1, le=500), cursor: str | None = None,
                conn=Depends(get_conn), user=Depends(current_user)):
    items = events_repo.list_events(conn, source_layer=source_layer, entity_id=entity_id, event_type=event_type,
                                    since=since, min_severity=min_severity, before=parse_cursor(cursor),
                                    limit=limit)
    return page(items, limit, "timestamp")


@router.post("/ingest", status_code=202)
def ingest(event: dict, user=Depends(require("admin"))):
    """Testing without MQTT: the event is published on the bus and the worker processes it
    like any other (so the AI still sees all events in order, from one process)."""
    layer = event.get("source_layer") if event.get("source_layer") in VALID_LAYERS else "digital"
    topic = f"secsys/{layer}/api_ingest"
    bus.publish(topic, event)
    return {"queued": True, "topic": topic}


@router.websocket("/stream")
async def stream(websocket: WebSocket, token: str | None = None):
    """Live feed. Browsers can't set headers on WebSockets, so the JWT goes in ?token=..."""
    try:
        decode_token(token or "")
    except HTTPException:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    hub.clients.add(websocket)
    try:
        while True:
            await websocket.receive_text()   # we don't expect messages; this just waits for disconnect
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(websocket)


@router.get("/{event_id}")
def get_event(event_id: str, conn=Depends(get_conn), user=Depends(current_user)):
    event = events_repo.get(conn, as_uuid(event_id))
    if event is None:
        raise HTTPException(404, "event not found")
    return event
