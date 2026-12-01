"""Secret Hitler rules engine (official rules, see docs/Secret_Hitler_Rules_CN.md).

The engine is pure and synchronous: it holds the full hidden state and exposes
``handle_action`` to mutate it and ``view_for`` to produce what a given player is
allowed to see. It knows nothing about networking.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..base import BotMove, GameEngine, GameError, PlayerInfo
from .constants import (
    ELECTION_TRACKER_LIMIT,
    FASCIST_POLICIES_TO_WIN,
    FASCIST_POLICY_COUNT,
    FASCIST_TRACKS,
    HITLER_ZONE,
    LIBERAL_POLICIES_TO_WIN,
    LIBERAL_POLICY_COUNT,
    MAX_PLAYERS,
    MIN_PLAYERS,
    ROLE_DISTRIBUTION,
    TERM_LIMIT_RELAX_AT,
    VETO_UNLOCK,
    Party,
    Phase,
    Policy,
    Power,
    Role,
    hitler_knows_fascists,
    track_for,
)

POLICY_TEXT = {Policy.LIBERAL: "Liberal", Policy.FASCIST: "Fascist"}
PARTY_TEXT = {Party.LIBERAL: "Liberal", Party.FASCIST: "Fascist"}


@dataclass
class PlayerState:
    info: PlayerInfo
    seat: int
    role: Role
    alive: bool = True

    @property
    def id(self) -> str:
        return self.info.id

    @property
    def name(self) -> str:
        return self.info.name


class SecretHitlerGame(GameEngine):
    game_type = "secret_hitler"
    min_players = MIN_PLAYERS
    max_players = MAX_PLAYERS

    def __init__(self, players: List[PlayerInfo], seed: Optional[int] = None) -> None:
        super().__init__(players, seed)
        self.rng = random.Random(seed)
        self.bot_rng = random.Random(None if seed is None else seed + 1)
        n = len(players)
        liberals, fascists = ROLE_DISTRIBUTION[n]
        roles = [Role.LIBERAL] * liberals + [Role.FASCIST] * fascists + [Role.HITLER]
        self.rng.shuffle(roles)

        self.players: List[PlayerState] = [
            PlayerState(info=p, seat=i, role=roles[i]) for i, p in enumerate(players)
        ]
        self._by_id: Dict[str, PlayerState] = {p.id: p for p in self.players}
        self.track = track_for(n)
        self.powers: List[Optional[Power]] = FASCIST_TRACKS[self.track]

        self.deck: List[Policy] = [Policy.LIBERAL] * LIBERAL_POLICY_COUNT + [Policy.FASCIST] * FASCIST_POLICY_COUNT
        self.rng.shuffle(self.deck)
        self.discard_pile: List[Policy] = []

        self.liberal_policies = 0
        self.fascist_policies = 0
        self.election_tracker = 0

        self.phase = Phase.NOMINATION
        self.president_seat = self.rng.randrange(n)
        self.resume_after_seat: Optional[int] = None  # set by special election
        self.nominee_id: Optional[str] = None
        self.chancellor_id: Optional[str] = None
        self.last_president_id: Optional[str] = None
        self.last_chancellor_id: Optional[str] = None

        self.votes: Dict[str, bool] = {}
        self.last_election: Optional[Dict[str, Any]] = None
        self.hand: List[Policy] = []
        self.veto_rejected = False
        self.pending_power: Optional[Power] = None
        self.peek_cards: List[Policy] = []
        self.investigated_ids: set = set()
        self.investigations: Dict[str, List[Dict[str, str]]] = {}

        self.winner: Optional[Party] = None
        self.win_reason: Optional[str] = None
        self.log: List[Dict[str, Any]] = []
        # Enacted governments: {presidentId, chancellorId, passed, policy}. ``passed``
        # (the 2 cards the President handed over) is private to that government;
        # only the bot strategy reads it, and only for its own governments.
        self.governments: List[Dict[str, Any]] = []
        self._passed: List[Policy] = []

        self._log("start", f"Game started with {n} players, using the {self.track}-player Fascist board.")
        self._log("president", f"{self.president.name} is the presidential candidate.")

    # ------------------------------------------------------------------ helpers
    @property
    def president(self) -> PlayerState:
        return self.players[self.president_seat]

    @property
    def is_over(self) -> bool:
        return self.phase is Phase.GAME_OVER

    @property
    def alive_players(self) -> List[PlayerState]:
        return [p for p in self.players if p.alive]

    @property
    def veto_unlocked(self) -> bool:
        return self.fascist_policies >= VETO_UNLOCK

    def player(self, player_id: Optional[str]) -> PlayerState:
        p = self._by_id.get(player_id or "")
        if p is None:
            raise GameError("You are not in this game")
        return p

    def _log(self, kind: str, text: str) -> None:
        self.log.append({"id": len(self.log), "type": kind, "text": text})

    def _require_phase(self, *phases: Phase) -> None:
        if self.phase not in phases:
            raise GameError("You cannot do that right now")

    def _require_president(self, player_id: str) -> None:
        if player_id != self.president.id:
            raise GameError("Only the President can do that")

    def _target(self, payload: Dict[str, Any]) -> PlayerState:
        target = self._by_id.get(str(payload.get("targetId", "")))
        if target is None:
            raise GameError("Target player not found")
        if not target.alive:
            raise GameError("Target player has been executed")
        return target

    def eligible_chancellor_ids(self) -> List[str]:
        limited = {self.last_chancellor_id}
        if len(self.alive_players) > TERM_LIMIT_RELAX_AT:
            limited.add(self.last_president_id)
        return [
            p.id
            for p in self.alive_players
            if p.id != self.president.id and p.id not in limited
        ]

    def _next_alive_seat(self, seat: int) -> int:
        n = len(self.players)
        for step in range(1, n + 1):
            candidate = (seat + step) % n
            if self.players[candidate].alive:
                return candidate
        raise RuntimeError("no alive players")

    def _reshuffle_if_needed(self) -> None:
        if len(self.deck) < 3:
            self.deck.extend(self.discard_pile)
            self.discard_pile = []
            self.rng.shuffle(self.deck)
            self._log("reshuffle", "Fewer than 3 cards left in the draw pile; the discard pile was shuffled back in.")

    def _end_game(self, winner: Party, reason: str) -> None:
        self.winner = winner
        self.win_reason = reason
        self.phase = Phase.GAME_OVER
        self.hand = []
        self.peek_cards = []
        self.pending_power = None
        self._log("game_over", f"{PARTY_TEXT[winner]}s win! {reason}")

    def _start_next_round(self) -> None:
        """Pass the presidency on and open a new nomination."""
        if self.resume_after_seat is not None:
            base = self.resume_after_seat
            self.resume_after_seat = None
        else:
            base = self.president_seat
        self.president_seat = self._next_alive_seat(base)
        self.nominee_id = None
        self.chancellor_id = None
        self.hand = []
        self.veto_rejected = False
        self.pending_power = None
        self.peek_cards = []
        self.phase = Phase.NOMINATION
        self._log("president", f"{self.president.name} is the presidential candidate.")

    def _enact(self, policy: Policy) -> bool:
        """Place a policy on its track. Returns True if the game ended."""
        if policy is Policy.LIBERAL:
            self.liberal_policies += 1
        else:
            self.fascist_policies += 1
        self._log("policy", f"A {POLICY_TEXT[policy]} policy was enacted.")
        if self.liberal_policies >= LIBERAL_POLICIES_TO_WIN:
            self._end_game(Party.LIBERAL, "5 Liberal policies were enacted.")
            return True
        if self.fascist_policies >= FASCIST_POLICIES_TO_WIN:
            self._end_game(Party.FASCIST, "6 Fascist policies were enacted.")
            return True
        if policy is Policy.FASCIST and self.fascist_policies == VETO_UNLOCK:
            self._log("veto", "Veto power is unlocked.")
        return False

    def _advance_election_tracker(self) -> None:
        """Increase the tracker; on 3 enact the top policy (chaos). Then start next round."""
        self.election_tracker += 1
        if self.election_tracker >= ELECTION_TRACKER_LIMIT:
            self.election_tracker = 0
            policy = self.deck.pop(0)
            self._log("chaos", "3 governments failed in a row. The country is in chaos and the top policy was enacted.")
            # Chaos clears term limits and never grants a presidential power.
            self.last_president_id = None
            self.last_chancellor_id = None
            if self._enact(policy):
                return
            self._reshuffle_if_needed()
        self._start_next_round()

    def _enact_from_government(self, policy: Policy) -> None:
        if self._enact(policy):
            return
        self._reshuffle_if_needed()
        power = self.powers[self.fascist_policies - 1] if policy is Policy.FASCIST else None
        if power is None:
            self._start_next_round()
            return
        self.pending_power = power
        self.phase = Phase.EXECUTIVE_ACTION
        self.hand = []
        if power is Power.PEEK:
            self.peek_cards = list(self.deck[:3])
        self._log("power", f"President {self.president.name} gains a presidential power: {_POWER_TEXT[power]}.")

    # ------------------------------------------------------------------ actions
    def handle_action(self, player_id: str, action: str, payload: Dict[str, Any]) -> None:
        actor = self.player(player_id)
        if self.is_over:
            raise GameError("The game is over")
        if not actor.alive:
            raise GameError("Executed players cannot act")
        handler = getattr(self, f"_act_{action}", None)
        if handler is None:
            raise GameError(f"Unknown action: {action}")
        handler(actor, payload or {})

    def _act_nominate(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.NOMINATION)
        self._require_president(actor.id)
        target = self._target(payload)
        if target.id not in self.eligible_chancellor_ids():
            raise GameError("That player is term-limited and cannot be nominated as Chancellor")
        self.nominee_id = target.id
        self.votes = {}
        self.phase = Phase.ELECTION
        self._log("nominate", f"President {actor.name} nominated {target.name} as Chancellor.")

    def _act_vote(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.ELECTION)
        ja = payload.get("ja")
        if not isinstance(ja, bool):
            raise GameError("Vote must be Ja or Nein")
        self.votes[actor.id] = ja  # may change vote until everyone has voted
        if len(self.votes) < len(self.alive_players):
            return
        self._resolve_election()

    def _resolve_election(self) -> None:
        ja_count = sum(1 for v in self.votes.values() if v)
        passed = ja_count * 2 > len(self.alive_players)
        nominee = self.player(self.nominee_id)
        self.last_election = {
            "presidentId": self.president.id,
            "nomineeId": nominee.id,
            "votes": dict(self.votes),
            "passed": passed,
        }
        self.votes = {}
        nein_count = len(self.last_election["votes"]) - ja_count
        if not passed:
            self._log("election", f"The vote failed (Ja {ja_count} : Nein {nein_count}).")
            self.nominee_id = None
            self._advance_election_tracker()
            return

        self._log("election", f"The vote passed (Ja {ja_count} : Nein {nein_count}). {nominee.name} is elected Chancellor.")
        self.chancellor_id = nominee.id
        self.nominee_id = None
        self.election_tracker = 0
        self.last_president_id = self.president.id
        self.last_chancellor_id = nominee.id
        if self.fascist_policies >= HITLER_ZONE and nominee.role is Role.HITLER:
            self._end_game(Party.FASCIST, "Hitler was elected Chancellor after 3 Fascist policies.")
            return
        self.hand = [self.deck.pop(0) for _ in range(3)]
        self.veto_rejected = False
        self.phase = Phase.PRESIDENT_DISCARD

    def _discard_index(self, payload: Dict[str, Any]) -> int:
        index = payload.get("index")
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(self.hand):
            raise GameError("Invalid policy card")
        return index

    def _act_discard(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.PRESIDENT_DISCARD, Phase.CHANCELLOR_DISCARD)
        if self.phase is Phase.PRESIDENT_DISCARD:
            self._require_president(actor.id)
            self.discard_pile.append(self.hand.pop(self._discard_index(payload)))
            self._passed = list(self.hand)
            self.phase = Phase.CHANCELLOR_DISCARD
            self._log("legislate", f"President {actor.name} discarded a policy and passed two to the Chancellor.")
            return
        if actor.id != self.chancellor_id:
            raise GameError("Only the Chancellor can do that")
        self.discard_pile.append(self.hand.pop(self._discard_index(payload)))
        enacted = self.hand.pop()
        self.governments.append(
            {"presidentId": self.president.id, "chancellorId": actor.id, "passed": self._passed, "policy": enacted}
        )
        self._enact_from_government(enacted)

    def _act_propose_veto(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.CHANCELLOR_DISCARD)
        if actor.id != self.chancellor_id:
            raise GameError("Only the Chancellor can propose a veto")
        if not self.veto_unlocked:
            raise GameError("Veto power is not unlocked yet")
        if self.veto_rejected:
            raise GameError("The President already rejected a veto this session")
        self.phase = Phase.VETO_RESPONSE
        self._log("veto", f"Chancellor {actor.name} proposed a veto.")

    def _act_veto_response(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.VETO_RESPONSE)
        self._require_president(actor.id)
        accept = payload.get("accept")
        if not isinstance(accept, bool):
            raise GameError("Please accept or reject")
        if not accept:
            self.veto_rejected = True
            self.phase = Phase.CHANCELLOR_DISCARD
            self._log("veto", f"President {actor.name} rejected the veto. The Chancellor must enact a policy.")
            return
        self.discard_pile.extend(self.hand)
        self.hand = []
        self._log("veto", f"President {actor.name} accepted the veto. Both policies were discarded.")
        self._reshuffle_if_needed()
        self._advance_election_tracker()

    def _act_use_power(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.EXECUTIVE_ACTION)
        self._require_president(actor.id)
        power = self.pending_power
        if power is Power.PEEK:
            raise GameError("Please finish the policy peek first")
        target = self._target(payload)
        if target.id == actor.id:
            raise GameError("You cannot choose yourself")

        if power is Power.INVESTIGATE:
            if target.id in self.investigated_ids:
                raise GameError("That player has already been investigated")
            self.investigated_ids.add(target.id)
            self.investigations.setdefault(actor.id, []).append(
                {"targetId": target.id, "party": target.role.party.value}
            )
            self._log("investigate", f"President {actor.name} investigated {target.name}'s party membership.")
            self._start_next_round()
        elif power is Power.SPECIAL_ELECTION:
            self._log("special_election", f"President {actor.name} called a special election and chose {target.name} as the next presidential candidate.")
            self.resume_after_seat = self.president_seat
            self.president_seat = target.seat
            self.nominee_id = None
            self.chancellor_id = None
            self.pending_power = None
            self.phase = Phase.NOMINATION
            self._log("president", f"{target.name} is the presidential candidate.")
        elif power is Power.EXECUTE:
            target.alive = False
            self._log("execute", f"President {actor.name} executed {target.name}.")
            if target.role is Role.HITLER:
                self._end_game(Party.LIBERAL, f"{target.name} was Hitler and has been executed.")
                return
            self._start_next_round()

    def _act_end_peek(self, actor: PlayerState, payload: Dict[str, Any]) -> None:
        self._require_phase(Phase.EXECUTIVE_ACTION)
        self._require_president(actor.id)
        if self.pending_power is not Power.PEEK:
            raise GameError("The current power is not a policy peek")
        self._log("peek", f"President {actor.name} looked at the top 3 policies.")
        self._start_next_round()

    # ------------------------------------------------------------------ bots
    def _suspicion(self, me: PlayerState) -> Dict[str, float]:
        """How fascist ``me`` thinks each player is (higher = more suspicious).

        Built only from what ``me`` legitimately knows: public policy history,
        its own legislative sessions and its own investigation results.
        """
        score = {p.id: 0.0 for p in self.players}
        for gov in self.governments:
            pres, chanc, policy, passed = gov["presidentId"], gov["chancellorId"], gov["policy"], gov["passed"]
            delta = 1.0 if policy is Policy.FASCIST else -0.6
            score[pres] += delta
            score[chanc] += delta
            if me.id == pres and policy is Policy.FASCIST and Policy.LIBERAL in passed:
                score[chanc] += 10  # I handed over a Liberal and they still enacted Fascist
            if me.id == chanc:
                if Policy.LIBERAL in passed:
                    score[pres] -= 0.5
                else:
                    score[pres] += 0.7  # only Fascists handed to me: a lie, or a bad draw
        for result in self.investigations.get(me.id, []):
            score[result["targetId"]] += 10 if result["party"] == Party.FASCIST.value else -10
        score[me.id] = -100.0
        return score

    def bot_action(self, player_id: str) -> Optional[BotMove]:
        """Computer player. Each bot only uses what its own player is allowed to know.

        Liberals track suspicion and refuse risky governments once Hitler can win
        by election. Fascists protect each other; Hitler plays like a Liberal to
        earn trust.
        """
        me = self._by_id.get(player_id)
        if me is None or not me.alive or self.is_over:
            return None
        rng = self.bot_rng
        fascist = me.role.party is Party.FASCIST
        hitler_bot = me.role is Role.HITLER
        known = {i: r for i, r in self._known_roles(me).items() if self._by_id[i].alive}
        teammates = list(known)
        hitler = [i for i, r in known.items() if r == Role.HITLER.value]
        susp = self._suspicion(me)
        noise = {i: rng.random() * 0.5 for i in susp}
        is_pres = me.id == self.president.id
        others = [p.id for p in self.alive_players if p.id != me.id]
        danger = self.fascist_policies >= HITLER_ZONE
        last_chance = self.election_tracker >= ELECTION_TRACKER_LIMIT - 1

        def most_trusted(ids: List[str]) -> str:
            return min(ids, key=lambda i: susp[i] + noise[i])

        def most_suspicious(ids: List[str]) -> str:
            return max(ids, key=lambda i: susp[i] + noise[i])

        def keep_liberal() -> bool:
            """Whether this bot wants a Liberal policy enacted right now."""
            if not fascist:
                return True
            if hitler_bot:  # look trustworthy, but help out once close to winning
                return self.fascist_policies < 4 and rng.random() < 0.75
            return self.fascist_policies < 2 and rng.random() < 0.25  # occasional cover

        def discard_index() -> int:
            bad = Policy.FASCIST if keep_liberal() else Policy.LIBERAL
            return self.hand.index(bad) if bad in self.hand else 0

        if self.phase is Phase.NOMINATION and is_pres:
            eligible = self.eligible_chancellor_ids()
            if fascist and not hitler_bot:
                prefer = hitler if danger and hitler else teammates
                choices = [i for i in eligible if i in prefer]
                if choices and (danger or rng.random() < 0.6):
                    return "nominate", {"targetId": rng.choice(choices)}
            return "nominate", {"targetId": most_trusted(eligible)}

        if self.phase is Phase.ELECTION and me.id not in self.votes:
            pres, nominee = self.president.id, self.nominee_id or ""
            if fascist and not hitler_bot:
                if {pres, nominee} & (set(known) | {me.id}):
                    return "vote", {"ja": True}
                # Unknown players are Liberals: vote like one to blend in.
            if me.id in (pres, nominee):
                return "vote", {"ja": True}
            if danger and susp[nominee] > -1 and not (last_chance and susp[nominee] <= 0):
                return "vote", {"ja": False}  # an unproven Chancellor might be Hitler
            limit = 2.5 if last_chance else 1.0
            return "vote", {"ja": susp[pres] + susp[nominee] + noise[nominee] < limit}

        if self.phase is Phase.PRESIDENT_DISCARD and is_pres and self.hand:
            return "discard", {"index": discard_index()}

        if self.phase is Phase.CHANCELLOR_DISCARD and me.id == self.chancellor_id and self.hand:
            index = discard_index()
            hopeless = all(c is self.hand[index] for c in self.hand)  # nothing I want to enact
            if self.veto_unlocked and not self.veto_rejected and hopeless:
                return "propose_veto", {}
            return "discard", {"index": index}

        if self.phase is Phase.VETO_RESPONSE and is_pres:
            # Liberals trust a veto unless it would trigger chaos.
            accept = (not fascist or hitler_bot) and not last_chance
            return "veto_response", {"accept": accept}

        if self.phase is Phase.EXECUTIVE_ACTION and is_pres:
            power = self.pending_power
            if power is Power.PEEK:
                return "end_peek", {}
            if power is Power.INVESTIGATE:
                targets = [i for i in others if i not in self.investigated_ids] or others
                if fascist:
                    return "use_power", {"targetId": rng.choice(targets)}
                # Investigate whoever is least resolved: not proven either way.
                return "use_power", {"targetId": min(targets, key=lambda i: abs(susp[i]) + noise[i])}
            if power is Power.SPECIAL_ELECTION:
                if fascist and not hitler_bot and teammates:
                    return "use_power", {"targetId": rng.choice(teammates)}
                return "use_power", {"targetId": most_trusted(others)}
            if power is Power.EXECUTE:
                if fascist:
                    targets = [i for i in others if i not in known] or others
                    return "use_power", {"targetId": most_trusted(targets) if not hitler_bot else rng.choice(targets)}
                return "use_power", {"targetId": most_suspicious(others)}
        return None

    # ------------------------------------------------------------------ views
    def _known_roles(self, viewer: PlayerState) -> Dict[str, str]:
        if viewer.role is Role.LIBERAL:
            return {}
        if viewer.role is Role.HITLER and not hitler_knows_fascists(len(self.players)):
            return {}
        return {
            p.id: p.role.value
            for p in self.players
            if p.id != viewer.id and p.role is not Role.LIBERAL
        }

    def view_for(self, player_id: Optional[str]) -> Dict[str, Any]:
        viewer = self._by_id.get(player_id or "")
        over = self.is_over
        known = self._known_roles(viewer) if viewer else {}
        in_election = self.phase is Phase.ELECTION

        players = []
        for p in self.players:
            role: Optional[str] = None
            if over or (viewer and p.id == viewer.id):
                role = p.role.value
            elif p.id in known:
                role = known[p.id]
            players.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "avatar": p.info.avatar,
                    "seat": p.seat,
                    "alive": p.alive,
                    "role": role,
                    "hasVoted": in_election and p.id in self.votes,
                }
            )

        me: Optional[Dict[str, Any]] = None
        if viewer:
            hand: List[str] = []
            if (self.phase is Phase.PRESIDENT_DISCARD and viewer.id == self.president.id) or (
                self.phase in (Phase.CHANCELLOR_DISCARD, Phase.VETO_RESPONSE)
                and viewer.id == self.chancellor_id
            ):
                hand = [c.value for c in self.hand]
            peek = (
                [c.value for c in self.peek_cards]
                if self.pending_power is Power.PEEK and viewer.id == self.president.id
                else []
            )
            me = {
                "id": viewer.id,
                "role": viewer.role.value,
                "party": viewer.role.party.value,
                "alive": viewer.alive,
                "hand": hand,
                "peek": peek,
                "myVote": self.votes.get(viewer.id) if in_election else None,
                "investigations": list(self.investigations.get(viewer.id, [])),
            }

        return {
            "gameType": self.game_type,
            "phase": self.phase.value,
            "track": self.track,
            "powers": [p.value if p else None for p in self.powers],
            "players": players,
            "presidentId": self.president.id,
            "chancellorId": self.chancellor_id,
            "nomineeId": self.nominee_id,
            "lastPresidentId": self.last_president_id,
            "lastChancellorId": self.last_chancellor_id,
            "eligibleChancellorIds": self.eligible_chancellor_ids() if self.phase is Phase.NOMINATION else [],
            "investigatedIds": sorted(self.investigated_ids),
            "liberalPolicies": self.liberal_policies,
            "fascistPolicies": self.fascist_policies,
            "electionTracker": self.election_tracker,
            "deckCount": len(self.deck),
            "discardCount": len(self.discard_pile),
            "vetoUnlocked": self.veto_unlocked,
            "vetoRejected": self.veto_rejected,
            "pendingPower": self.pending_power.value if self.pending_power else None,
            "lastElection": self.last_election,
            "winner": self.winner.value if self.winner else None,
            "winReason": self.win_reason,
            "log": self.log[-50:],
            "me": me,
        }


_POWER_TEXT = {
    Power.INVESTIGATE: "Investigate loyalty",
    Power.SPECIAL_ELECTION: "Special election",
    Power.PEEK: "Policy peek",
    Power.EXECUTE: "Execution",
}
