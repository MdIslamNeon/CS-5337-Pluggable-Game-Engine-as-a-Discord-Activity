from __future__ import annotations

import dataclasses

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client():
    settings = dataclasses.replace(Settings(), allow_dev_login=True)
    with TestClient(create_app(settings)) as c:
        yield c


def dev_login(client: TestClient, name: str) -> str:
    resp = client.post("/api/auth/dev", json={"name": name})
    assert resp.status_code == 200, resp.text
    return resp.json()["sessionToken"]


def recv_until(ws, msg_type: str):
    while True:
        msg = ws.receive_json()
        if msg["type"] == msg_type:
            return msg["data"]


def test_auth_required(client):
    assert client.get("/api/auth/me").status_code == 401
    token = dev_login(client, "Alice")
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.json()["user"]["name"] == "Alice"


def test_dev_login_disabled_by_default():
    settings = dataclasses.replace(Settings(), allow_dev_login=False)
    with TestClient(create_app(settings)) as c:
        assert c.post("/api/auth/dev", json={"name": "x"}).status_code == 403


def test_full_flow_over_websocket(client):
    tokens = [dev_login(client, f"P{i}") for i in range(5)]
    sockets = [client.websocket_connect(f"/api/ws?token={t}&channelId=c1") for t in tokens]
    conns = [s.__enter__() for s in sockets]
    try:
        for ws in conns:
            assert recv_until(ws, "session")["user"]
            recv_until(ws, "lobby.rooms")

        conns[0].send_json({"type": "lobby.create", "data": {"name": "Test", "maxPlayers": 5}})
        room = recv_until(conns[0], "room.state")["room"]
        code = room["id"]
        for ws in conns[1:]:
            rooms = recv_until(ws, "lobby.rooms")["rooms"]
            assert rooms[0]["id"] == code

        for ws in conns[1:]:
            ws.send_json({"type": "lobby.join", "data": {"roomId": code}})
            recv_until(ws, "room.state")

        # Non-host cannot start.
        conns[1].send_json({"type": "room.start", "data": {}})
        assert "host" in recv_until(conns[1], "error")["message"]

        conns[0].send_json({"type": "room.start", "data": {}})
        views = []
        for ws in conns:
            while True:
                state = recv_until(ws, "room.state")
                if state["game"]:
                    views.append(state["game"])
                    break
        assert all(v["phase"] == "nomination" for v in views)
        assert len({v["me"]["id"] for v in views}) == 5
        # Each player only sees their own role (plus team knowledge).
        for v in views:
            if v["me"]["role"] == "liberal":
                assert [p for p in v["players"] if p["role"]] == [
                    p for p in v["players"] if p["id"] == v["me"]["id"]
                ]

        president = views[0]["presidentId"]
        pres_ws = conns[[v["me"]["id"] for v in views].index(president)]
        target = views[0]["eligibleChancellorIds"][0]
        pres_ws.send_json({"type": "game.action", "data": {"action": "nominate", "payload": {"targetId": target}}})
        state = recv_until(pres_ws, "room.state")
        assert state["game"]["phase"] == "election"
        assert state["game"]["nomineeId"] == target
    finally:
        for s in sockets:
            s.__exit__(None, None, None)


@pytest.fixture()
def fast_bot_client():
    settings = dataclasses.replace(Settings(), allow_dev_login=True, bot_delay_seconds=0)
    with TestClient(create_app(settings)) as c:
        yield c


def test_add_and_remove_bots(client):
    host, guest = dev_login(client, "Host"), dev_login(client, "Guest")
    with client.websocket_connect(f"/api/ws?token={host}&channelId=c1") as ws, \
            client.websocket_connect(f"/api/ws?token={guest}&channelId=c1") as ws2:
        recv_until(ws, "lobby.rooms")
        recv_until(ws2, "lobby.rooms")
        ws.send_json({"type": "lobby.create", "data": {"maxPlayers": 5}})
        code = recv_until(ws, "room.state")["room"]["id"]
        for _ in range(4):
            ws.send_json({"type": "room.addBot", "data": {}})
            room = recv_until(ws, "room.state")["room"]
        bots = [m for m in room["members"] if m["is_bot"]]
        assert len(bots) == 4 and all(m["online"] for m in bots)

        ws.send_json({"type": "room.addBot", "data": {}})
        assert "full" in recv_until(ws, "error")["message"]

        # A real player joining a full room takes a bot's seat.
        ws2.send_json({"type": "lobby.join", "data": {"roomId": code}})
        room = recv_until(ws2, "room.state")["room"]
        assert len(room["members"]) == 5
        assert sum(m["is_bot"] for m in room["members"]) == 3

        ws2.send_json({"type": "room.addBot", "data": {}})
        assert "host" in recv_until(ws2, "error")["message"]

        bot_id = next(m["id"] for m in room["members"] if m["is_bot"])
        ws.send_json({"type": "room.removeBot", "data": {"botId": bot_id}})
        while len(room["members"]) != 4:
            room = recv_until(ws, "room.state")["room"]
        assert bot_id not in {m["id"] for m in room["members"]}


def test_start_fills_empty_seats_with_bots_that_play(fast_bot_client):
    client = fast_bot_client
    token = dev_login(client, "Solo")
    with client.websocket_connect(f"/api/ws?token={token}&channelId=c1") as ws:
        recv_until(ws, "lobby.rooms")
        ws.send_json({"type": "lobby.create", "data": {"maxPlayers": 6}})
        recv_until(ws, "room.state")
        ws.send_json({"type": "room.start", "data": {}})
        while True:
            state = recv_until(ws, "room.state")
            if state["game"]:
                break
        assert len(state["room"]["members"]) == 6
        assert len(state["game"]["players"]) == 6
        assert sum(m["is_bot"] for m in state["room"]["members"]) == 5

        # Play our own turns randomly; bots handle the rest until the game ends.
        import random

        rng = random.Random(0)
        for _ in range(2000):
            g = state["game"]
            if g["phase"] == "game_over":
                break
            me = g["me"]
            action = None
            if me["alive"]:
                is_pres = me["id"] == g["presidentId"]
                others = [p["id"] for p in g["players"] if p["alive"] and p["id"] != me["id"]]
                if g["phase"] == "nomination" and is_pres:
                    action = ("nominate", {"targetId": rng.choice(g["eligibleChancellorIds"])})
                elif g["phase"] == "election" and me["myVote"] is None:
                    action = ("vote", {"ja": True})
                elif g["phase"] in ("president_discard", "chancellor_discard") and me["hand"]:
                    action = ("discard", {"index": 0})
                elif g["phase"] == "veto_response" and is_pres:
                    action = ("veto_response", {"accept": False})
                elif g["phase"] == "executive_action" and is_pres:
                    if g["pendingPower"] == "peek":
                        action = ("end_peek", {})
                    else:
                        targets = [o for o in others if o not in g["investigatedIds"]]
                        action = ("use_power", {"targetId": rng.choice(targets)})
            if action:
                ws.send_json({"type": "game.action", "data": {"action": action[0], "payload": action[1]}})
            state = recv_until(ws, "room.state")
        assert state["game"]["phase"] == "game_over"
