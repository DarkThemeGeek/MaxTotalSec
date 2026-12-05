from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.api.v1.common import as_uuid
from backend.app.db import get_conn
from backend.app.repositories import actions as actions_repo
from backend.app.security import current_user, require
from backend.app.services import actions, bus

router = APIRouter(prefix="/actions", tags=["actions"])


class ActionBody(BaseModel):
    type: Literal["revoke_session", "block_ip", "disable_badge", "lock_zone"]
    target: str
    incident_id: UUID | None = None
    reason: str | None = None


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except LookupError:
        raise HTTPException(404, "action not found")
    except actions.ActionError as exc:
        raise HTTPException(409, str(exc))


@router.get("")
def list_actions(conn=Depends(get_conn), user=Depends(current_user)):
    return actions_repo.list_actions(conn)


@router.get("/pending")
def pending(conn=Depends(get_conn), user=Depends(require("responder"))):
    """The approval queue for the phone app."""
    return actions_repo.list_actions(conn, status="pending_approval")


@router.post("", status_code=201)
def create(body: ActionBody, conn=Depends(get_conn), user=Depends(require("responder"))):
    return _run(actions.create, conn, type=body.type, target=body.target, incident_id=body.incident_id,
                reason=body.reason, requested_by=user["username"], publish=bus.publish)


@router.post("/{action_id}/approve")
def approve(action_id: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    return _run(actions.approve, conn, as_uuid(action_id), user["username"], publish=bus.publish)


@router.post("/{action_id}/reject")
def reject(action_id: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    return _run(actions.reject, conn, as_uuid(action_id), user["username"])


@router.post("/{action_id}/reverse")
def reverse(action_id: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    return _run(actions.reverse, conn, as_uuid(action_id), user["username"], publish=bus.publish)
