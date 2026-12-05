from fastapi import APIRouter, Depends, HTTPException

from backend.app.db import get_conn
from backend.app.repositories import honeytokens
from backend.app.security import current_user, require

router = APIRouter(prefix="/honeypot", tags=["honeypot"])


@router.get("/hits")
def hits(conn=Depends(get_conn), user=Depends(current_user)):
    """Interactions captured by the decoys: source, service, commands attempted."""
    return honeytokens.hits(conn)


@router.get("/honeytokens")
def list_honeytokens(conn=Depends(get_conn), user=Depends(current_user)):
    return honeytokens.list_all(conn)


@router.post("/honeytokens/{token_id}/rotate")
def rotate(token_id: str, conn=Depends(get_conn), user=Depends(require("admin"))):
    token = honeytokens.rotate(conn, token_id)
    if token is None:
        raise HTTPException(404, "honeytoken not found")
    return token
