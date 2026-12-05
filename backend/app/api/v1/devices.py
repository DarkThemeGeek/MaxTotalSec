from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.app.db import get_conn
from backend.app.repositories import push_tokens
from backend.app.security import current_user

router = APIRouter(prefix="/devices", tags=["devices"])


class PushTokenBody(BaseModel):
    token: str = Field(min_length=10)   # e.g. ExponentPushToken[xxxxxxxx]


@router.post("/push-token", status_code=201)
def register_push_token(body: PushTokenBody, conn=Depends(get_conn), user=Depends(current_user)):
    push_tokens.upsert(conn, body.token, user["username"])
    return {"registered": True}
