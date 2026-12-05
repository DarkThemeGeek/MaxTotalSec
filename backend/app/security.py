"""Login with JWT and the three roles from the contract.

Demo accounts (synthetic, for the hackathon only):
    analyst / analyst123     read everything, acknowledge and resolve incidents
    responder / responder123 + approve / reject / reverse actions, lock zones
    admin / admin123         + everything (manual ingest)
"""

import hmac
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.config import auth_settings

ROLE_LEVEL = {"analyst": 1, "responder": 2, "admin": 3}

DEMO_USERS = {
    "analyst": {"password": "analyst123", "role": "analyst", "display_name": "SOC Analyst"},
    "responder": {"password": "responder123", "role": "responder", "display_name": "On-call Responder"},
    "admin": {"password": "admin123", "role": "admin", "display_name": "Administrator"},
}

_bearer = HTTPBearer(auto_error=False)


def authenticate(username: str, password: str) -> dict | None:
    user = DEMO_USERS.get(username)
    if user and hmac.compare_digest(user["password"], password):
        return {"username": username, "role": user["role"], "display_name": user["display_name"]}
    return None


def create_token(user: dict) -> tuple[str, int]:
    expires_in = auth_settings.token_hours * 3600
    payload = {"sub": user["username"], "role": user["role"],
               "exp": datetime.now(timezone.utc) + timedelta(seconds=expires_in)}
    return jwt.encode(payload, auth_settings.jwt_secret, algorithm="HS256"), expires_in


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, auth_settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token")
    user = DEMO_USERS.get(payload.get("sub"))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown user")
    return {"username": payload["sub"], "role": user["role"], "display_name": user["display_name"]}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    return decode_token(credentials.credentials)


def require(role: str):
    """Dependency factory: require at least this role (analyst < responder < admin)."""
    def checker(user: dict = Depends(current_user)) -> dict:
        if ROLE_LEVEL[user["role"]] < ROLE_LEVEL[role]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"requires role {role}")
        return user
    return checker
