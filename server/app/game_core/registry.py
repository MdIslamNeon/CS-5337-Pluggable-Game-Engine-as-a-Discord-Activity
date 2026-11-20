from __future__ import annotations

from typing import Dict, List, Optional, Type

from .base import GameEngine, GameError, PlayerInfo
from .secret_hitler import SecretHitlerGame

GAME_REGISTRY: Dict[str, Type[GameEngine]] = {
    SecretHitlerGame.game_type: SecretHitlerGame,
}


def get_game_class(game_type: str) -> Type[GameEngine]:
    try:
        return GAME_REGISTRY[game_type]
    except KeyError:
        raise GameError(f"Unknown game type: {game_type}") from None


def create_game(game_type: str, players: List[PlayerInfo], seed: Optional[int] = None) -> GameEngine:
    return get_game_class(game_type)(players, seed=seed)
