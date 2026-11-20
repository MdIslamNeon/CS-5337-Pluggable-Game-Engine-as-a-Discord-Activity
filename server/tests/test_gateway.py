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

        conns[0].send_json({"type": "lobby.create", "data": {"name": "Test"}})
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
