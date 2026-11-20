from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Tuple


class Party(str, Enum):
    LIBERAL = "liberal"
    FASCIST = "fascist"


class Role(str, Enum):
    LIBERAL = "liberal"
    FASCIST = "fascist"
    HITLER = "hitler"

    @property
    def party(self) -> Party:
        return Party.LIBERAL if self is Role.LIBERAL else Party.FASCIST


class Policy(str, Enum):
    LIBERAL = "liberal"
    FASCIST = "fascist"


class Phase(str, Enum):
    NOMINATION = "nomination"
    ELECTION = "election"
    PRESIDENT_DISCARD = "president_discard"
    CHANCELLOR_DISCARD = "chancellor_discard"
    VETO_RESPONSE = "veto_response"
    EXECUTIVE_ACTION = "executive_action"
    GAME_OVER = "game_over"


class Power(str, Enum):
    INVESTIGATE = "investigate"
    SPECIAL_ELECTION = "special_election"
    PEEK = "peek"
    EXECUTE = "execute"


MIN_PLAYERS = 5
MAX_PLAYERS = 10

LIBERAL_POLICY_COUNT = 6
FASCIST_POLICY_COUNT = 11

LIBERAL_POLICIES_TO_WIN = 5
FASCIST_POLICIES_TO_WIN = 6
HITLER_ZONE = 3  # fascist policies needed before "Hitler elected chancellor" wins
VETO_UNLOCK = 5
ELECTION_TRACKER_LIMIT = 3
TERM_LIMIT_RELAX_AT = 5  # with this many alive players or fewer, only last chancellor is term-limited

# players -> (liberals, fascists excluding Hitler)
ROLE_DISTRIBUTION: Dict[int, Tuple[int, int]] = {
    5: (3, 1),
    6: (4, 1),
    7: (4, 2),
    8: (5, 2),
    9: (5, 3),
    10: (6, 3),
}

_I, _S, _P, _E = Power.INVESTIGATE, Power.SPECIAL_ELECTION, Power.PEEK, Power.EXECUTE

# Power granted when the Nth fascist policy (index N-1) is enacted.
FASCIST_TRACKS: Dict[str, List[Optional[Power]]] = {
    "5-6": [None, None, _P, _E, _E, None],
    "7-8": [None, _I, _S, _E, _E, None],
    "9-10": [_I, _I, _S, _E, _E, None],
}


def track_for(player_count: int) -> str:
    if player_count <= 6:
        return "5-6"
    if player_count <= 8:
        return "7-8"
    return "9-10"


def hitler_knows_fascists(player_count: int) -> bool:
    return player_count <= 6
