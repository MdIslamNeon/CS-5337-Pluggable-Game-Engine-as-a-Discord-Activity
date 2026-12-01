"""Lobby system: room creation, joining, leaving and starting games."""
from __future__ import annotations

import secrets
import string
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from ..game_core import GameEngine, GameError, PlayerInfo, create_game, get_game_class
from ..login import User
from ..login.models import portrait_for

ROOM_CODE_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1")
ROOM_CODE_LENGTH = 5


class LobbyError(Exception):
    pass


class RoomStatus(str, Enum):
    WAITING = "waiting"
    PLAYING = "playing"
    FINISHED = "finished"


@dataclass
class Room:
    id: str
    name: str
    host_id: str
    game_type: str
    max_players: int
    channel_id: str
    members: List[User] = field(default_factory=list)  # in join order = seat order
    game: Optional[GameEngine] = None
    created_at: float = field(default_factory=time.time)
    bot_counter: int = 0

    @property
    def humans(self) -> List[User]:
        return [u for u in self.members if not u.is_bot]

    @property
    def bots(self) -> List[User]:
        return [u for u in self.members if u.is_bot]

    def new_bot(self) -> User:
        taken = {u.name for u in self.members}
        while True:
            self.bot_counter += 1
            name = f"Bot {self.bot_counter}"
            if name not in taken:
                break
        bot_id = f"bot:{self.id}:{self.bot_counter}"
        return User(id=bot_id, name=name, avatar=portrait_for(bot_id), is_bot=True)

    @property
    def status(self) -> RoomStatus:
        if self.game is None:
            return RoomStatus.WAITING
        return RoomStatus.FINISHED if self.game.is_over else RoomStatus.PLAYING

    @property
    def game_player_ids(self) -> List[str]:
        return [p.id for p in self.game.player_infos] if self.game else []

    def member(self, user_id: str) -> Optional[User]:
        return next((u for u in self.members if u.id == user_id), None)

    def summary(self) -> Dict[str, Any]:
        cls = get_game_class(self.game_type)
        return {
            "id": self.id,
            "name": self.name,
            "hostId": self.host_id,
            "gameType": self.game_type,
            "status": self.status.value,
            "playerCount": len(self.members),
            "botCount": len(self.bots),
            "minPlayers": cls.min_players,
            "maxPlayers": self.max_players,
        }

    def detail(self) -> Dict[str, Any]:
        data = self.summary()
        in_game = set(self.game_player_ids)
        data["members"] = [
            {**u.to_dict(), "isHost": u.id == self.host_id, "inGame": u.id in in_game}
            for u in self.members
        ]
        return data


class LobbyService:
    def __init__(self, seed: Optional[int] = None) -> None:
        self.rooms: Dict[str, Room] = {}
        self.user_room: Dict[str, str] = {}
        self._seed = seed

    # ---------------------------------------------------------------- queries
    def list_rooms(self, channel_id: Optional[str] = None) -> List[Dict[str, Any]]:
        rooms = [r for r in self.rooms.values() if channel_id is None or r.channel_id == channel_id]
        rooms.sort(key=lambda r: r.created_at, reverse=True)
        return [r.summary() for r in rooms]

    def room_of(self, user_id: str) -> Optional[Room]:
        room_id = self.user_room.get(user_id)
        return self.rooms.get(room_id) if room_id else None

    def get_room(self, room_id: str) -> Room:
        room = self.rooms.get((room_id or "").strip().upper())
        if room is None:
            raise LobbyError("Room not found")
        return room

    # -------------------------------------------------------------- commands
    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LENGTH))
            if code not in self.rooms:
                return code

    def create_room(
        self,
        user: User,
        name: str = "",
        channel_id: str = "",
        game_type: str = "secret_hitler",
        max_players: Optional[int] = None,
    ) -> Room:
        try:
            cls = get_game_class(game_type)
        except GameError as e:
            raise LobbyError(str(e)) from None
        max_players = int(max_players or cls.max_players)
        if not cls.min_players <= max_players <= cls.max_players:
            raise LobbyError(f"Max players must be between {cls.min_players} and {cls.max_players}")
        self.leave_room(user)
        room = Room(
            id=self._new_code(),
            name=(name or "").strip()[:32] or f"{user.name}'s room",
            host_id=user.id,
            game_type=game_type,
            max_players=max_players,
            channel_id=channel_id or "",
            members=[user],
        )
        self.rooms[room.id] = room
        self.user_room[user.id] = room.id
        return room

    def join_room(self, user: User, room_id: str) -> Room:
        room = self.get_room(room_id)
        if room.member(user.id):
            return room
        # While a game runs, anyone may join: game players get their seat back,
        # everyone else spectates.
        if room.status is RoomStatus.WAITING and len(room.members) >= room.max_players:
            if not room.bots:
                raise LobbyError("The room is full")
            room.members.remove(room.bots[-1])  # a real player takes a bot's seat
        self.leave_room(user)
        room.members.append(user)
        self.user_room[user.id] = room.id
        return room

    def leave_room(self, user: User) -> Optional[Room]:
        """Remove the user from their room. Returns the room if it still exists."""
        room = self.room_of(user.id)
        if room is None:
            return None
        room.members = [u for u in room.members if u.id != user.id]
        self.user_room.pop(user.id, None)
        if not room.humans:  # bots never keep a room alive on their own
            del self.rooms[room.id]
            return None
        if room.host_id == user.id:
            room.host_id = room.humans[0].id
        return room

    def add_bot(self, user: User) -> Room:
        room = self._host_room(user)
        if room.status is not RoomStatus.WAITING:
            raise LobbyError("Bots can only be added before the game starts")
        if len(room.members) >= room.max_players:
            raise LobbyError("The room is full")
        room.members.append(room.new_bot())
        return room

    def remove_bot(self, user: User, bot_id: str) -> Room:
        room = self._host_room(user)
        if room.status is not RoomStatus.WAITING:
            raise LobbyError("Bots can only be removed before the game starts")
        bot = room.member(bot_id)
        if bot is None or not bot.is_bot:
            raise LobbyError("Bot not found")
        room.members.remove(bot)
        return room

    def start_game(self, user: User) -> Room:
        room = self._room_for(user)
        if room.host_id != user.id:
            raise LobbyError("Only the host can start the game")
        if room.status is RoomStatus.PLAYING:
            raise LobbyError("The game is already in progress")
        # Empty seats (up to the room's player count) are filled with bots.
        while len(room.members) < room.max_players:
            room.members.append(room.new_bot())
        players = [PlayerInfo(id=u.id, name=u.name, avatar=u.avatar) for u in room.members]
        try:
            room.game = create_game(room.game_type, players, seed=self._seed)
        except GameError as e:
            raise LobbyError(str(e)) from None
        return room

    def back_to_room(self, user: User) -> Room:
        """After a game ends, the host returns everyone to the waiting room."""
        room = self._room_for(user)
        if room.host_id != user.id:
            raise LobbyError("Only the host can do this")
        if room.status is RoomStatus.PLAYING:
            raise LobbyError("The game is not over yet")
        room.game = None
        # Spectators who joined mid-game may push the room over its limit:
        # drop bots first, then the latest arrivals.
        while len(room.members) > room.max_players:
            extra = room.bots[-1] if room.bots else room.members[-1]
            room.members.remove(extra)
            self.user_room.pop(extra.id, None)
        return room

    def game_action(self, user: User, action: str, payload: Dict[str, Any]) -> Room:
        room = self._room_for(user)
        if room.game is None:
            raise LobbyError("The game has not started yet")
        room.game.handle_action(user.id, action, payload)  # may raise GameError
        return room

    def _host_room(self, user: User) -> Room:
        room = self._room_for(user)
        if room.host_id != user.id:
            raise LobbyError("Only the host can do this")
        return room

    def _room_for(self, user: User) -> Room:
        room = self.room_of(user.id)
        if room is None:
            raise LobbyError("You are not in a room")
        return room
