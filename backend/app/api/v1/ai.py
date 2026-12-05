from fastapi import APIRouter, Depends, HTTPException

from backend.app.api.v1.common import as_uuid
from backend.app.db import get_conn
from backend.app.security import require
from backend.app.services import summaries

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/summarize/{incident_id}")
def summarize(incident_id: str, conn=Depends(get_conn), user=Depends(require("analyst"))):
    """Advisory summary + suggested next steps. Stored on the incident (field `summary`).
    Never executes anything: actions still need a responder's approval."""
    result = summaries.summarize_incident(conn, as_uuid(incident_id))
    if result is None:
        raise HTTPException(404, "incident not found")
    return result
