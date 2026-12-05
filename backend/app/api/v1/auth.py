from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.security import authenticate, create_token, current_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginBody(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginBody):
    user = authenticate(body.username, body.password)
    if user is None:
        raise HTTPException(401, "wrong username or password")
    token, expires_in = create_token(user)
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "role": user["role"]}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user
