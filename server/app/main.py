"""Application entry point: wires gateway, login, lobby and gameCore together.

Run from the ``server`` directory:  uvicorn app.main:app --port 3001 --reload
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import Settings, settings as default_settings
from .gateway import GatewayHub, router
from .lobby import LobbyService
from .login import LoginError, LoginService


def create_app(settings: Optional[Settings] = None, login: Optional[LoginService] = None) -> FastAPI:
    settings = settings or default_settings
    login = login or LoginService(settings)
    lobby = LobbyService()
    hub = GatewayHub(lobby, settings.disconnect_grace_seconds, settings.bot_delay_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await login.close()

    app = FastAPI(title="Secret Hitler Discord Activity", lifespan=lifespan)
    app.state.settings = settings
    app.state.login = login
    app.state.lobby = lobby
    app.state.hub = hub

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.websocket("/api/ws")
    async def websocket_endpoint(ws: WebSocket, token: str = "", channelId: str = "") -> None:
        try:
            user = login.authenticate(token)
        except LoginError:
            await ws.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        await ws.accept()
        await hub.serve(ws, user, channelId)

    # Serve the built client in production (`npm run build` in client/).
    if settings.client_dist.is_dir():
        app.mount("/", StaticFiles(directory=settings.client_dist, html=True), name="client")

    return app


logging.basicConfig(level=logging.INFO)
app = create_app()
