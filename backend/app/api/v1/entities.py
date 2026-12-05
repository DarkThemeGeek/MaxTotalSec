from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from backend.app.db import get_conn
from backend.app.repositories import entities as entities_repo
from backend.app.repositories import events as events_repo
from backend.app.repositories import incidents as incidents_repo
from backend.app.security import current_user, require
from backend.app.services import bus

router = APIRouter(tags=["entities"])
EntityType = Literal["user", "device", "zone"]


@router.get("/entities")
def list_entities(type: EntityType | None = None, conn=Depends(get_conn), user=Depends(current_user)):
    return entities_repo.list_entities(conn, type)


@router.get("/entities/{entity_type}/{entity_id}")
def get_entity(entity_type: EntityType, entity_id: str, conn=Depends(get_conn), user=Depends(current_user)):
    entity = entities_repo.get(conn, entity_type, entity_id)
    if entity is None:
        raise HTTPException(404, "entity not found")
    open_incidents = [i for i in incidents_repo.list_incidents(conn, limit=200)
                      if i["entity_type"] == entity_type and i["entity_id"] == entity_id and i["status"] != "resolved"]
    return {**entity,
            "recent_events": events_repo.recent_for_entity(conn, entity_type, entity_id),
            "open_incidents": open_incidents}


@router.get("/risk/scores")
def risk_scores(conn=Depends(get_conn), user=Depends(current_user)):
    """Current score per entity, highest first."""
    return [{"type": e["type"], "id": e["id"], "display_name": e["display_name"], "risk_score": e["risk_score"],
             "updated_at": e["updated_at"]} for e in entities_repo.list_entities(conn)]


@router.post("/risk/retrain", status_code=202)
def retrain(user=Depends(require("admin"))):
    """Asks the worker (the only process that scores) to retrain the AI on synthetic history
    plus this session's normal live events. Watch: docker compose logs worker."""
    bus.publish("secsys/control/retrain", {"requested_by": user["username"]})
    return {"queued": True}
