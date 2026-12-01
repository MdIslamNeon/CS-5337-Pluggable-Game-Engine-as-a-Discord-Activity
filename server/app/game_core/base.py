"""Pluggable game engine interface.

Every game plugged into gameCore implements ``GameEngine``. The lobby only talks
to games through this interface, so new games can be added by registering a new
subclass in ``registry.py``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

BotMove = Tuple[str, Dict[str, Any]]


class GameError(Exception):
    """Raised when a player sends an illegal action. The message is shown to the player."""


@dataclass(frozen=True)
class PlayerInfo:
    id: str
    name: str
    avatar: str


class GameEngine(ABC):
    game_type: str = ""
    min_players: int = 1
    max_players: int = 1

    def __init__(self, players: List[PlayerInfo], seed: Optional[int] = None) -> None:
        if not self.min_players <= len(players) <= self.max_players:
            raise GameError(
                f"Needs {self.min_players}-{self.max_players} players, currently {len(players)}"
            )
        self.player_infos = list(players)

    @abstractmethod
    def handle_action(self, player_id: str, action: str, payload: Dict[str, Any]) -> None:
        """Apply an action or raise GameError."""

    @abstractmethod
    def view_for(self, player_id: Optional[str]) -> Dict[str, Any]:
        """Return the game state visible to ``player_id`` (None = spectator)."""

    def bot_action(self, player_id: str) -> Optional[BotMove]:
        """Return the ``(action, payload)`` a computer player would make now, or None
        if ``player_id`` has nothing to do. Games without bot support keep the default."""
        return None

    @property
    @abstractmethod
    def is_over(self) -> bool:
        ...
