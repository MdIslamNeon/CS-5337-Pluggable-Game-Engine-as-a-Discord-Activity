"""HTTP side of the gateway (HTTPS in production, behind Discord's proxy)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from ..game_core import GAME_REGISTRY
from ..login import LoginError, LoginService, User


class DiscordLoginBody(BaseModel):
    code: str


class DevLoginBody(BaseModel):
    name: str


def _login_service(request: Request) -> LoginService:
    return request.app.state.login


def bearer_token(authorization: Optional[str] = Header(default=None)) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def current_user(
    token: Optional[str] = Depends(bearer_token),
    login: LoginService = Depends(_login_service),
) -> User:
    try:
        return login.authenticate(token)
    except LoginError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from None


router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict:
    return {"ok": True}


@router.get("/config")
def public_config(request: Request) -> dict:
    return {"allowDevLogin": request.app.state.settings.allow_dev_login}


@router.post("/auth/discord")
async def login_discord(body: DiscordLoginBody, login: LoginService = Depends(_login_service)) -> dict:
    try:
        access_token, session_token, user = await login.login_with_discord_code(body.code)
    except LoginError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from None
    return {"accessToken": access_token, "sessionToken": session_token, "user": user.to_dict()}


@router.post("/auth/dev")
def login_dev(body: DevLoginBody, login: LoginService = Depends(_login_service)) -> dict:
    try:
        session_token, user = login.dev_login(body.name)
    except LoginError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from None
    return {"sessionToken": session_token, "user": user.to_dict()}


@router.get("/auth/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"user": user.to_dict()}


@router.get("/games")
def games() -> dict:
    return {
        "games": [
            {"type": t, "minPlayers": cls.min_players, "maxPlayers": cls.max_players}
            for t, cls in GAME_REGISTRY.items()
        ]
    }


@router.get("/lobby/rooms")
def rooms(request: Request, channelId: Optional[str] = None, user: User = Depends(current_user)) -> dict:
    return {"rooms": request.app.state.lobby.list_rooms(channelId)}
