from fastapi import APIRouter, Depends, HTTPException

from backend.app.db import get_conn
from backend.app.repositories import actions as actions_repo
from backend.app.repositories import zones as zones_repo
from backend.app.security import current_user, require
from backend.app.services import actions, bus

router = APIRouter(prefix="/zones", tags=["zones"])


@router.get("")
def list_zones(conn=Depends(get_conn), user=Depends(current_user)):
    return zones_repo.list_zones(conn)


@router.post("/{zone_id}/lock")
def lock(zone_id: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    if zones_repo.get(conn, zone_id) is None:
        raise HTTPException(404, "zone not found")
    action = actions.create(conn, type="lock_zone", target=zone_id, reason="Locked from console",
                            requested_by=user["username"], publish=bus.publish)
    return {"zone": zones_repo.get(conn, zone_id), "action": action}


@router.post("/{zone_id}/unlock")
def unlock(zone_id: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    if zones_repo.get(conn, zone_id) is None:
        raise HTTPException(404, "zone not found")
    reversed_action = None
    for action in actions_repo.list_actions(conn, status="executed"):
        if action["type"] == "lock_zone" and action["target"] == zone_id:
            reversed_action = actions.reverse(conn, action["id"], user["username"], publish=bus.publish)
    zone = zones_repo.set_locked(conn, zone_id, False)
    return {"zone": zone, "action": reversed_action}
