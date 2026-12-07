"""Login system: Discord OAuth code exchange and session tokens.

There is no registration; any Discord user can sign in. After a successful
login the client receives a session token which it uses for every HTTP call
(``Authorization: Bearer``) and for the WebSocket (``?token=``).
"""
from __future__ import annotations

import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import httpx

from ..config import Settings
from .models import User, discord_avatar_url, portrait_for


class LoginError(Exception):
    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class _Session:
    user: User
    expires_at: float


class SessionStore:
    def __init__(self, ttl_seconds: int) -> None:
        self.ttl = ttl_seconds
        self._sessions: Dict[str, _Session] = {}

    def create(self, user: User) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = _Session(user, time.time() + self.ttl)
        return token

    def get(self, token: Optional[str]) -> Optional[User]:
        if not token:
            return None
        session = self._sessions.get(token)
        if session is None:
            return None
        if session.expires_at < time.time():
            del self._sessions[token]
            return None
        return session.user


class LoginService:
    def __init__(self, settings: Settings, http: Optional[httpx.AsyncClient] = None) -> None:
        self.settings = settings
        self.sessions = SessionStore(settings.session_ttl_seconds)
        self._http = http

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=10)
        return self._http

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()

    async def login_with_discord_code(self, code: str) -> Tuple[str, str, User]:
        """Exchange an OAuth code for an access token and identify the user.

        Returns (discord_access_token, session_token, user).
        """
        if not code:
            raise LoginError("Missing authorization code", 400)
        if not self.settings.discord_client_id or not self.settings.discord_client_secret:
            raise LoginError("Discord client credentials are not configured on the server", 500)
        client = await self._client()
        token_resp = await client.post(
            f"{self.settings.discord_api_base}/oauth2/token",
            data={
                "client_id": self.settings.discord_client_id,
                "client_secret": self.settings.discord_client_secret,
                "grant_type": "authorization_code",
                "code": code,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if token_resp.status_code != 200:
            raise LoginError("Discord authorization failed")
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise LoginError("Discord did not return an access_token")

        me_resp = await client.get(
            f"{self.settings.discord_api_base}/users/@me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if me_resp.status_code != 200:
            raise LoginError("Could not fetch Discord user info")
        data = me_resp.json()
        user_id = str(data["id"])
        name = data.get("global_name") or data.get("username") or "Player"
        user = User(id=user_id, name=name, avatar=discord_avatar_url(user_id, data.get("avatar")))
        return access_token, self.sessions.create(user), user

    def dev_login(self, name: str) -> Tuple[str, User]:
        """Login without Discord, for local testing in a normal browser."""
        if not self.settings.allow_dev_login:
            raise LoginError("Dev login is disabled (set ALLOW_DEV_LOGIN=true)", 403)
        name = (name or "").strip()[:24]
        if not name:
            raise LoginError("Please enter a nickname", 400)
        user_id = f"dev-{uuid.uuid4().hex[:12]}"
        user = User(id=user_id, name=name, avatar=portrait_for(user_id), is_dev=True)
        return self.sessions.create(user), user

    def authenticate(self, token: Optional[str]) -> User:
        user = self.sessions.get(token)
        if user is None:
            raise LoginError("Session expired, please log in again")
        return user
