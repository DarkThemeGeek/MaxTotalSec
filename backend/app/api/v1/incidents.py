from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.app.api.v1.common import as_uuid, page, parse_cursor
from backend.app.db import get_conn
from backend.app.repositories import actions as actions_repo
from backend.app.repositories import events as events_repo
from backend.app.repositories import incidents as incidents_repo
from backend.app.security import current_user, require

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("")
def list_incidents(status: Literal["open", "acknowledged", "resolved"] | None = None,
                   min_severity: int | None = Query(None, ge=0, le=100),
                   limit: int = Query(50, ge=1, le=200), cursor: str | None = None,
                   conn=Depends(get_conn), user=Depends(current_user)):
    items = incidents_repo.list_incidents(conn, status, min_severity, parse_cursor(cursor), limit)
    return page(items, limit, "created_at")


@router.get("/{incident_id}")
def get_incident(incident_id: str, conn=Depends(get_conn), user=Depends(current_user)):
    iid = as_uuid(incident_id)
    incident = incidents_repo.get(conn, iid)
    if incident is None:
        raise HTTPException(404, "incident not found")
    return {**incident,
            "timeline": events_repo.for_incident(conn, iid),
            "actions": actions_repo.list_actions(conn, incident_id=iid)}


@router.post("/{incident_id}/acknowledge")
def acknowledge(incident_id: str, conn=Depends(get_conn), user=Depends(require("analyst"))):
    incident = incidents_repo.get(conn, as_uuid(incident_id))
    if incident is None:
        raise HTTPException(404, "incident not found")
    if incident["status"] == "resolved":
        raise HTTPException(409, "incident is already resolved")
    return incidents_repo.set_status(conn, incident["id"], "acknowledged")


class ResolveBody(BaseModel):
    note: str = Field(min_length=1)


@router.post("/{incident_id}/resolve")
def resolve(incident_id: str, body: ResolveBody, conn=Depends(get_conn), user=Depends(require("analyst"))):
    incident = incidents_repo.get(conn, as_uuid(incident_id))
    if incident is None:
        raise HTTPException(404, "incident not found")
    return incidents_repo.set_status(conn, incident["id"], "resolved", f"{body.note} (by {user['username']})")
