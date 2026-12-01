from __future__ import annotations

from typing import List, Optional

import pytest

from app.game_core import GameError, PlayerInfo, create_game
from app.game_core.secret_hitler import SecretHitlerGame
from app.game_core.secret_hitler.constants import Phase, Policy, Power, Role

L, F = Policy.LIBERAL, Policy.FASCIST


def make_game(n: int = 5, roles: Optional[List[Role]] = None, deck: Optional[List[Policy]] = None,
              president: int = 0) -> SecretHitlerGame:
    players = [PlayerInfo(id=f"u{i}", name=f"P{i}", avatar="p1") for i in range(n)]
    game = SecretHitlerGame(players, seed=1)
    if roles:
        for p, r in zip(game.players, roles):
            p.role = r
    if deck is not None:
        game.deck = list(deck)
    game.president_seat = president
    return game


def elect(game: SecretHitlerGame, chancellor: str, ja: bool = True) -> None:
    game.handle_action(game.president.id, "nominate", {"targetId": chancellor})
    for p in game.alive_players:
        game.handle_action(p.id, "vote", {"ja": ja})


def legislate(game: SecretHitlerGame, chancellor: str, keep: Policy) -> None:
    """Elect `chancellor` and make the government enact `keep` (must be in the drawn hand)."""
    elect(game, chancellor)
    hand = game.hand
    drop = next(i for i, c in enumerate(hand) if c is not keep) if any(c is not keep for c in hand) else 0
    game.handle_action(game.president.id, "discard", {"index": drop})
    drop = next((i for i, c in enumerate(game.hand) if c is not keep), 0)
    game.handle_action(chancellor, "discard", {"index": drop})


R5 = [Role.LIBERAL, Role.LIBERAL, Role.LIBERAL, Role.FASCIST, Role.HITLER]
R7 = [Role.LIBERAL] * 4 + [Role.FASCIST, Role.FASCIST, Role.HITLER]


@pytest.mark.parametrize("n,lib,fas", [(5, 3, 1), (6, 4, 1), (7, 4, 2), (8, 5, 2), (9, 5, 3), (10, 6, 3)])
def test_role_distribution(n, lib, fas):
    game = make_game(n)
    roles = [p.role for p in game.players]
    assert roles.count(Role.LIBERAL) == lib
    assert roles.count(Role.FASCIST) == fas
    assert roles.count(Role.HITLER) == 1
    assert len(game.deck) == 17


def test_player_count_limits():
    with pytest.raises(GameError):
        create_game("secret_hitler", [PlayerInfo(id=str(i), name="x", avatar="p1") for i in range(4)])


def test_role_knowledge_small_game():
    game = make_game(5, R5)
    def known(pid):
        return {p["id"]: p["role"] for p in game.view_for(pid)["players"] if p["role"] and p["id"] != pid}
    assert known("u0") == {}
    assert known("u3") == {"u4": "hitler"}
    assert known("u4") == {"u3": "fascist"}  # Hitler knows the fascist in 5-6 player games


def test_role_knowledge_large_game():
    game = make_game(7, R7)
    def known(pid):
        return {p["id"]: p["role"] for p in game.view_for(pid)["players"] if p["role"] and p["id"] != pid}
    assert known("u6") == {}  # Hitler does not know fascists in 7+ games
    assert known("u4") == {"u5": "fascist", "u6": "hitler"}


def test_term_limits_and_relaxation():
    game = make_game(7, R7, deck=[L] * 17)
    legislate(game, "u1", L)
    # President u1 now; last president u0 and last chancellor u1 are limited.
    assert game.president.id == "u1"
    assert "u0" not in game.eligible_chancellor_ids()
    with pytest.raises(GameError):
        game.handle_action("u1", "nominate", {"targetId": "u0"})

    game5 = make_game(5, R5, deck=[L] * 17)
    legislate(game5, "u1", L)
    eligible = game5.eligible_chancellor_ids()
    assert "u0" in eligible  # only last chancellor is limited with 5 alive players
    assert "u1" not in eligible


def test_failed_elections_trigger_chaos():
    game = make_game(5, R5, deck=[F] + [L] * 16)
    game.last_chancellor_id = "u2"
    for i in range(3):
        target = next(pid for pid in game.eligible_chancellor_ids())
        elect(game, target, ja=False)
    assert game.fascist_policies == 1
    assert game.election_tracker == 0
    assert game.last_chancellor_id is None and game.last_president_id is None
    assert game.phase is Phase.NOMINATION
    assert game.pending_power is None
    assert game.president.id == "u3"


def test_tie_vote_fails():
    game = make_game(6, [Role.LIBERAL] * 4 + [Role.FASCIST, Role.HITLER])
    game.handle_action("u0", "nominate", {"targetId": "u1"})
    for i, p in enumerate(game.players):
        game.handle_action(p.id, "vote", {"ja": i < 3})
    assert game.election_tracker == 1
    assert game.last_election["passed"] is False


def test_legislative_session_and_hand_privacy():
    game = make_game(5, R5, deck=[L, F, F] + [L] * 14)
    elect(game, "u1")
    assert game.phase is Phase.PRESIDENT_DISCARD
    assert game.view_for("u0")["me"]["hand"] == ["liberal", "fascist", "fascist"]
    assert game.view_for("u1")["me"]["hand"] == []
    with pytest.raises(GameError):
        game.handle_action("u1", "discard", {"index": 0})
    game.handle_action("u0", "discard", {"index": 1})
    assert game.view_for("u1")["me"]["hand"] == ["liberal", "fascist"]
    assert game.view_for("u0")["me"]["hand"] == []
    game.handle_action("u1", "discard", {"index": 1})
    assert game.liberal_policies == 1
    assert game.discard_pile == [F, F]
    assert game.president.id == "u1"
    assert game.phase is Phase.NOMINATION


def test_hitler_elected_chancellor_after_three_fascist():
    game = make_game(5, R5)
    game.fascist_policies = 3
    elect(game, "u4")
    assert game.is_over and game.winner.value == "fascist"
    assert all(p["role"] for p in game.view_for("u0")["players"])  # roles revealed at game over


def test_hitler_elected_before_three_fascist_is_fine():
    game = make_game(5, R5, deck=[L] * 17)
    game.fascist_policies = 2
    elect(game, "u4")
    assert not game.is_over


def test_liberal_policy_win():
    game = make_game(5, R5, deck=[L] * 17)
    game.liberal_policies = 4
    legislate(game, "u1", L)
    assert game.is_over and game.winner.value == "liberal"


def test_execute_non_hitler_hides_role_and_hitler_ends_game():
    game = make_game(5, R5, deck=[F] * 17)
    game.fascist_policies = 3  # next fascist (4th) grants execution
    legislate(game, "u1", F)
    assert game.pending_power is Power.EXECUTE
    with pytest.raises(GameError):
        game.handle_action("u0", "use_power", {"targetId": "u0"})
    game.handle_action("u0", "use_power", {"targetId": "u2"})
    view = game.view_for("u1")
    dead = next(p for p in view["players"] if p["id"] == "u2")
    assert dead["alive"] is False and dead["role"] is None
    assert not game.is_over
    with pytest.raises(GameError):
        game.handle_action("u2", "vote", {"ja": True})

    game2 = make_game(5, R5, deck=[F] * 17)
    game2.fascist_policies = 3
    legislate(game2, "u1", F)
    game2.handle_action("u0", "use_power", {"targetId": "u4"})
    assert game2.is_over and game2.winner.value == "liberal"


def test_investigate_once_and_private_result():
    game = make_game(7, R7, deck=[F] * 17)
    game.fascist_policies = 1  # 2nd fascist on 7-8 board: investigate
    legislate(game, "u1", F)
    assert game.pending_power is Power.INVESTIGATE
    game.handle_action("u0", "use_power", {"targetId": "u6"})
    assert game.view_for("u0")["me"]["investigations"] == [{"targetId": "u6", "party": "fascist"}]
    assert game.view_for("u1")["me"]["investigations"] == []
    assert game.president.id == "u1"

    # Force another investigation by u1 on the same target.
    game.phase = Phase.EXECUTIVE_ACTION
    game.pending_power = Power.INVESTIGATE
    with pytest.raises(GameError):
        game.handle_action("u1", "use_power", {"targetId": "u6"})


def test_special_election_rotation():
    game = make_game(7, R7, deck=[F] * 17)
    game.fascist_policies = 2  # 3rd fascist on 7-8 board: special election
    legislate(game, "u1", F)
    assert game.pending_power is Power.SPECIAL_ELECTION
    game.handle_action("u0", "use_power", {"targetId": "u4"})
    assert game.president.id == "u4"
    assert game.phase is Phase.NOMINATION
    elect(game, "u2", ja=False)
    # Rotation resumes after the president who called the special election (u0).
    assert game.president.id == "u1"


def test_peek_power():
    deck = [F, F, F, L, F, L] + [L] * 11
    game = make_game(5, R5, deck=deck)
    game.fascist_policies = 2  # 3rd fascist on 5-6 board: peek
    legislate(game, "u1", F)
    assert game.pending_power is Power.PEEK
    assert game.view_for("u0")["me"]["peek"] == ["liberal", "fascist", "liberal"]
    assert game.view_for("u1")["me"]["peek"] == []
    game.handle_action("u0", "end_peek", {})
    assert game.phase is Phase.NOMINATION and game.president.id == "u1"


def test_veto_flow():
    game = make_game(5, R5, deck=[F] * 17)
    game.fascist_policies = 5
    elect(game, "u1")
    game.handle_action("u0", "discard", {"index": 0})
    game.handle_action("u1", "propose_veto", {})
    assert game.phase is Phase.VETO_RESPONSE
    game.handle_action("u0", "veto_response", {"accept": False})
    assert game.phase is Phase.CHANCELLOR_DISCARD
    with pytest.raises(GameError):
        game.handle_action("u1", "propose_veto", {})
    game.handle_action("u1", "discard", {"index": 0})
    assert game.is_over  # 6th fascist

    game2 = make_game(5, R5, deck=[F] * 17)
    game2.fascist_policies = 5
    elect(game2, "u1")
    game2.handle_action("u0", "discard", {"index": 0})
    game2.handle_action("u1", "propose_veto", {})
    game2.handle_action("u0", "veto_response", {"accept": True})
    assert game2.election_tracker == 1
    assert game2.fascist_policies == 5
    assert game2.president.id == "u1"


def test_veto_locked_before_five_fascist():
    game = make_game(5, R5, deck=[F] * 17)
    elect(game, "u1")
    game.handle_action("u0", "discard", {"index": 0})
    with pytest.raises(GameError):
        game.handle_action("u1", "propose_veto", {})


def test_reshuffle_when_deck_low():
    game = make_game(5, R5, deck=[L, L, F, L])
    game.discard_pile = [F] * 5
    legislate(game, "u1", L)
    assert len(game.deck) >= 3
    assert game.discard_pile == []


def test_random_games_always_terminate():
    import random

    for seed in range(200):
        rng = random.Random(seed)
        n = rng.randint(5, 10)
        players = [PlayerInfo(id=f"u{i}", name=f"P{i}", avatar="p1") for i in range(n)]
        game = SecretHitlerGame(players, seed=seed)
        for _ in range(2000):
            if game.is_over:
                break
            pres = game.president.id
            if game.phase is Phase.NOMINATION:
                game.handle_action(pres, "nominate", {"targetId": rng.choice(game.eligible_chancellor_ids())})
            elif game.phase is Phase.ELECTION:
                for p in game.alive_players:
                    if game.phase is Phase.ELECTION:
                        game.handle_action(p.id, "vote", {"ja": rng.random() < 0.6})
            elif game.phase is Phase.PRESIDENT_DISCARD:
                game.handle_action(pres, "discard", {"index": rng.randrange(3)})
            elif game.phase is Phase.CHANCELLOR_DISCARD:
                if game.veto_unlocked and not game.veto_rejected and rng.random() < 0.3:
                    game.handle_action(game.chancellor_id, "propose_veto", {})
                else:
                    game.handle_action(game.chancellor_id, "discard", {"index": rng.randrange(2)})
            elif game.phase is Phase.VETO_RESPONSE:
                game.handle_action(pres, "veto_response", {"accept": rng.random() < 0.5})
            elif game.phase is Phase.EXECUTIVE_ACTION:
                if game.pending_power is Power.PEEK:
                    game.handle_action(pres, "end_peek", {})
                else:
                    options = [p.id for p in game.alive_players if p.id != pres and p.id not in game.investigated_ids]
                    game.handle_action(pres, "use_power", {"targetId": rng.choice(options)})
            total = len(game.deck) + len(game.discard_pile) + len(game.hand) + game.liberal_policies + game.fascist_policies
            assert total == 17
            for p in game.players:
                game.view_for(p.id)
        assert game.is_over, f"seed {seed} did not finish"


@pytest.mark.parametrize("n", range(5, 11))
def test_bots_play_full_games(n):
    """Games played only by bots always reach game over using legal moves."""
    for seed in range(40):
        players = [PlayerInfo(id=f"u{i}", name=f"P{i}", avatar="p1") for i in range(n)]
        game = SecretHitlerGame(players, seed=seed)
        for _ in range(3000):
            if game.is_over:
                break
            moves = [(p.id, m) for p in game.players if (m := game.bot_action(p.id))]
            assert moves, f"nobody can act in phase {game.phase}"
            if game.phase is not Phase.ELECTION:
                assert len(moves) == 1
            for pid, (action, payload) in moves:
                game.handle_action(pid, action, payload)
        assert game.is_over, f"n={n} seed={seed} did not finish"
        assert all(game.bot_action(p.id) is None for p in game.players)


def test_bot_only_acts_on_its_turn():
    game = make_game(5)
    pres = game.president.id
    assert game.bot_action(pres)[0] == "nominate"
    assert all(game.bot_action(p.id) is None for p in game.players if p.id != pres)


@pytest.mark.parametrize("n", [5, 7, 10])
def test_bot_games_are_roughly_balanced(n):
    """Neither side should win almost every bot-only game."""
    liberal_wins = 0
    for seed in range(150):
        players = [PlayerInfo(id=f"u{i}", name=f"P{i}", avatar="p1") for i in range(n)]
        game = SecretHitlerGame(players, seed=seed)
        while not game.is_over:
            for pid, (action, payload) in [(p.id, m) for p in game.players if (m := game.bot_action(p.id))]:
                game.handle_action(pid, action, payload)
        liberal_wins += game.winner.value == "liberal"
    assert 0.3 <= liberal_wins / 150 <= 0.75, liberal_wins
