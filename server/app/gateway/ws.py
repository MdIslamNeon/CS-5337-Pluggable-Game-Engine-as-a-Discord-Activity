"""WebSocket side of the gateway.

All messages are JSON objects ``{"type": str, "data": {...}}``.

Client -> server
    ping
    lobby.list
    lobby.create    {name?, maxPlayers?, gameType?}
    lobby.join      {roomId}
    lobby.leave
    room.start                      (host; empty seats are filled with bots)
    room.addBot                     (host, waiting room)
    room.removeBot  {botId}         (host, waiting room)
    room.reset                      (host, after game over: back to waiting room)
    game.action     {action, payload}

Server -> client
    pong
    session         {user}
    lobby.rooms     {rooms}
    room.state      {room | null, game | null}
    error           {message}
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict, Optional, Set

from fastapi import WebSocket

from ..game_core import GameError
from ..lobby import LobbyError, LobbyService, Room
from ..login import User

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self.sockets: Dict[str, Set[WebSocket]] = {}
        self.users: Dict[str, User] = {}
        self.channels: Dict[str, str] = {}

    def add(self, user: User, ws: WebSocket, channel_id: str) -> None:
        self.sockets.setdefault(user.id, set()).add(ws)
        self.users[user.id] = user
        self.channels[user.id] = channel_id

    def remove(self, user: User, ws: WebSocket) -> bool:
        """Remove a socket. Returns True if the user has no sockets left."""
        conns = self.sockets.get(user.id)
        if conns is None:
            return True
        conns.discard(ws)
        if conns:
            return False
        del self.sockets[user.id]
        return True

    def is_online(self, user_id: str) -> bool:
        return user_id in self.sockets

    async def send(self, user_id: str, message: Dict[str, Any]) -> None:
        for ws in list(self.sockets.get(user_id, ())):
            try:
                await ws.send_json(message)
            except Exception:  # socket closed mid-send; cleanup happens in the reader loop
                log.debug("send to %s failed", user_id)


Handler = Callable[[User, Dict[str, Any]], Awaitable[None]]


class GatewayHub:
    def __init__(self, lobby: LobbyService, grace_seconds: float, bot_delay: float = 1.2) -> None:
        self.lobby = lobby
        self.conns = ConnectionManager()
        self.grace_seconds = grace_seconds
        self.bot_delay = bot_delay
        self._pending_leave: Dict[str, asyncio.Task] = {}
        self._bot_tasks: Dict[str, asyncio.Task] = {}
        self._handlers: Dict[str, Handler] = {
            "ping": self._on_ping,
            "lobby.list": self._on_list,
            "lobby.create": self._on_create,
            "lobby.join": self._on_join,
            "lobby.leave": self._on_leave,
            "room.start": self._on_start,
            "room.reset": self._on_reset,
            "room.addBot": self._on_add_bot,
            "room.removeBot": self._on_remove_bot,
            "game.action": self._on_game_action,
        }

    # ------------------------------------------------------------ lifecycle
    async def serve(self, ws: WebSocket, user: User, channel_id: str) -> None:
        self.conns.add(user, ws, channel_id)
        task = self._pending_leave.pop(user.id, None)
        if task:
            task.cancel()
        await ws.send_json({"type": "session", "data": {"user": user.to_dict()}})
        room = self.lobby.room_of(user.id)
        if room:
            await self.broadcast_room(room)  # also marks the user back online for others
        else:
            await self._send_rooms(user.id)
        try:
            while True:
                message = await ws.receive_json()
                await self.dispatch(user, message)
        except Exception as exc:  # WebSocketDisconnect or malformed frame
            if exc.__class__.__name__ != "WebSocketDisconnect":
                log.info("closing socket for %s: %r", user.id, exc)
        finally:
            if self.conns.remove(user, ws):
                await self._on_offline(user)

    async def _on_offline(self, user: User) -> None:
        room = self.lobby.room_of(user.id)
        if room is None:
            return
        await self.broadcast_room(room)
        # Give the player some time to reconnect (Discord iframes reload often).
        self._pending_leave[user.id] = asyncio.create_task(self._leave_later(user))

    async def _leave_later(self, user: User) -> None:
        try:
            await asyncio.sleep(self.grace_seconds)
        except asyncio.CancelledError:
            return
        self._pending_leave.pop(user.id, None)
        if self.conns.is_online(user.id):
            return
        room = self.lobby.room_of(user.id)
        if room is None:
            return
        # Players of a running game keep their seat so they can come back.
        game = room.game
        if game is not None and not game.is_over and user.id in room.game_player_ids:
            return
        remaining = self.lobby.leave_room(user)
        if remaining:
            await self.broadcast_room(remaining)
        await self.broadcast_lobby()

    async def dispatch(self, user: User, message: Any) -> None:
        if not isinstance(message, dict):
            await self._error(user, "Malformed message")
            return
        handler = self._handlers.get(str(message.get("type")))
        if handler is None:
            await self._error(user, f"Unknown message type: {message.get('type')}")
            return
        data = message.get("data") or {}
        if not isinstance(data, dict):
            await self._error(user, "Malformed message")
            return
        try:
            await handler(user, data)
        except (LobbyError, GameError) as e:
            await self._error(user, str(e))

    # ------------------------------------------------------------ broadcast
    async def _error(self, user: User, message: str) -> None:
        await self.conns.send(user.id, {"type": "error", "data": {"message": message}})

    async def _send_rooms(self, user_id: str) -> None:
        rooms = self.lobby.list_rooms(self.conns.channels.get(user_id) or None)
        await self.conns.send(user_id, {"type": "lobby.rooms", "data": {"rooms": rooms}})

    async def broadcast_lobby(self) -> None:
        for user_id in list(self.conns.sockets):
            if self.lobby.room_of(user_id) is None:
                await self._send_rooms(user_id)

    def room_state(self, room: Optional[Room], user_id: str) -> Dict[str, Any]:
        if room is None:
            return {"type": "room.state", "data": {"room": None, "game": None}}
        detail = room.detail()
        for m in detail["members"]:
            m["online"] = m["is_bot"] or self.conns.is_online(m["id"])
        game = room.game.view_for(user_id) if room.game else None
        return {"type": "room.state", "data": {"room": detail, "game": game}}

    async def broadcast_room(self, room: Room) -> None:
        for member in list(room.members):
            await self.conns.send(member.id, self.room_state(room, member.id))

    async def _after_room_change(self, room: Optional[Room]) -> None:
        if room is not None:
            await self.broadcast_room(room)
        await self.broadcast_lobby()

    # ------------------------------------------------------------ handlers
    async def _on_ping(self, user: User, data: Dict[str, Any]) -> None:
        await self.conns.send(user.id, {"type": "pong", "data": {}})

    async def _on_list(self, user: User, data: Dict[str, Any]) -> None:
        await self._send_rooms(user.id)

    async def _leave_current(self, user: User) -> None:
        old = self.lobby.room_of(user.id)
        if old is not None:
            remaining = self.lobby.leave_room(user)
            if remaining:
                await self.broadcast_room(remaining)

    async def _on_create(self, user: User, data: Dict[str, Any]) -> None:
        await self._leave_current(user)
        room = self.lobby.create_room(
            user,
            name=str(data.get("name") or ""),
            channel_id=self.conns.channels.get(user.id, ""),
            game_type=str(data.get("gameType") or "secret_hitler"),
            max_players=data.get("maxPlayers"),
        )
        await self._after_room_change(room)

    async def _on_join(self, user: User, data: Dict[str, Any]) -> None:
        target = self.lobby.get_room(str(data.get("roomId") or ""))
        current = self.lobby.room_of(user.id)
        if current is not None and current.id != target.id:
            await self._leave_current(user)
        room = self.lobby.join_room(user, target.id)
        await self._after_room_change(room)

    async def _on_leave(self, user: User, data: Dict[str, Any]) -> None:
        await self._leave_current(user)
        await self.conns.send(user.id, self.room_state(None, user.id))
        await self.broadcast_lobby()

    async def _on_start(self, user: User, data: Dict[str, Any]) -> None:
        room = self.lobby.start_game(user)
        await self._after_room_change(room)
        self._wake_bots(room)

    async def _on_reset(self, user: User, data: Dict[str, Any]) -> None:
        await self._after_room_change(self.lobby.back_to_room(user))

    async def _on_add_bot(self, user: User, data: Dict[str, Any]) -> None:
        await self._after_room_change(self.lobby.add_bot(user))

    async def _on_remove_bot(self, user: User, data: Dict[str, Any]) -> None:
        await self._after_room_change(self.lobby.remove_bot(user, str(data.get("botId") or "")))

    async def _on_game_action(self, user: User, data: Dict[str, Any]) -> None:
        payload = data.get("payload") or {}
        if not isinstance(payload, dict):
            raise LobbyError("Malformed message")
        room = self.lobby.game_action(user, str(data.get("action") or ""), payload)
        await self.broadcast_room(room)
        if room.game and room.game.is_over:
            await self.broadcast_lobby()
        self._wake_bots(room)

    # ------------------------------------------------------------ bots
    def _wake_bots(self, room: Room) -> None:
        """Make sure the room's bots get to act (one driver task per room)."""
        if not room.bots or room.game is None or room.game.is_over:
            return
        task = self._bot_tasks.get(room.id)
        if task is None or task.done():
            self._bot_tasks[room.id] = asyncio.create_task(self._drive_bots(room))

    async def _drive_bots(self, room: Room) -> None:
        """Let bots play until it is a human's turn or the game ends."""
        try:
            while True:
                await asyncio.sleep(self.bot_delay)
                game = room.game  # re-read: the host may have started a new game meanwhile
                if self.lobby.rooms.get(room.id) is not room or game is None or game.is_over:
                    return
                # Collect first, then apply: several bots may act at once (e.g. voting).
                moves = [(b.id, m) for b in room.bots if (m := game.bot_action(b.id))]
                acted = False
                for bot_id, (action, payload) in moves:
                    try:
                        game.handle_action(bot_id, action, payload)
                        acted = True
                    except GameError as e:  # state moved on since the move was chosen
                        log.debug("bot %s move %s rejected: %s", bot_id, action, e)
                if not acted:
                    return
                await self.broadcast_room(room)
                if game.is_over:
                    await self.broadcast_lobby()
        except Exception:
            log.exception("bot driver for room %s crashed", room.id)
        finally:
            if self._bot_tasks.get(room.id) is asyncio.current_task():
                del self._bot_tasks[room.id]
