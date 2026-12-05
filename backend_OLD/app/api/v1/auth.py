import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from backend.app.security import DEMO_USERS, authenticate, create_token, current_user
from backend.app.services import bus, login_guard

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("auth")


class LoginBody(BaseModel):
    username: str
    password: str


def _publish_failed_login(username: str, ip: str) -> None:
    """Every failed login becomes an event, so the console (and the AI) can show brute force.
    The typed username is attacker-controlled text: cut short, only ever shown as data."""
    shown = " ".join(username.split())[:64]
    known = username in DEMO_USERS
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_layer": "digital",
        "source_id": "api_login",
        # A real account -> the user; an unknown name -> the client address that tried it.
        "entity": {"type": "user", "id": username} if known else {"type": "device", "id": ip},
        "event_type": "login_failed",
        "severity": 0,
        "details": {"ip": ip, "username": shown, "known_user": known},
    }
    try:
        bus.publish("secsys/digital/auth", event)
    except Exception:   # never let monitoring break the login endpoint
        log.exception("could not publish login_failed")


@router.post("/login")
def login(body: LoginBody, request: Request):
    ip = login_guard.client_ip(request)
    login_guard.check_and_count(ip, body.username)       # 429 if this IP/username is throttled
    user = authenticate(body.username, body.password)
    if user is None:
        login_guard.record_failure(body.username)
        _publish_failed_login(body.username, ip)
        raise HTTPException(401, "wrong username or password")
    login_guard.record_success(body.username)
    token, expires_in = create_token(user)
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "role": user["role"]}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user
