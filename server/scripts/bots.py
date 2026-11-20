"""Fill a room with bots for local testing (needs ALLOW_DEV_LOGIN=true).

    python -m scripts.bots ROOMCODE --count 4 [--url http://127.0.0.1:3001] [--delay 0.8]

Bots join the room and play random legal moves; the host (you) still starts the game.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
from typing import Any, Dict, Optional

import httpx
import websockets


async def run_bot(base_url: str, room_code: str, name: str, delay: float) -> None:
    async with httpx.AsyncClient(base_url=base_url) as http:
        resp = await http.post("/api/auth/dev", json={"name": name})
        resp.raise_for_status()
        token = resp.json()["sessionToken"]

    ws_url = base_url.replace("http", "ws", 1) + f"/api/ws?token={token}&channelId=dev"
    async with websockets.connect(ws_url) as ws:

        async def send(type_: str, data: Optional[Dict[str, Any]] = None) -> None:
            await ws.send(json.dumps({"type": type_, "data": data or {}}))

        async def act(action: str, payload: Optional[Dict[str, Any]] = None) -> None:
            await asyncio.sleep(delay)
            await send("game.action", {"action": action, "payload": payload or {}})

        await send("lobby.join", {"roomId": room_code})
        async for raw in ws:
            msg = json.loads(raw)
            if msg["type"] == "error":
                print(f"[{name}] error: {msg['data']['message']}")
                continue
            if msg["type"] != "room.state" or not msg["data"]["game"]:
                if msg["type"] == "room.state" and msg["data"]["room"] is None:
                    return
                continue
            await play(msg["data"]["game"], act)


async def play(g: Dict[str, Any], act) -> None:
    me = g["me"]
    if not me or not me["alive"]:
        return
    phase = g["phase"]
    is_pres = me["id"] == g["presidentId"]
    others = [p["id"] for p in g["players"] if p["alive"] and p["id"] != me["id"]]

    if phase == "nomination" and is_pres:
        await act("nominate", {"targetId": random.choice(g["eligibleChancellorIds"])})
    elif phase == "election" and me["myVote"] is None:
        await act("vote", {"ja": random.random() < 0.7})
    elif phase == "president_discard" and is_pres and me["hand"]:
        await act("discard", {"index": random.randrange(len(me["hand"]))})
    elif phase == "chancellor_discard" and me["id"] == g["chancellorId"] and me["hand"]:
        if g["vetoUnlocked"] and not g["vetoRejected"] and random.random() < 0.3:
            await act("propose_veto")
        else:
            await act("discard", {"index": random.randrange(len(me["hand"]))})
    elif phase == "veto_response" and is_pres:
        await act("veto_response", {"accept": random.random() < 0.5})
    elif phase == "executive_action" and is_pres:
        if g["pendingPower"] == "peek":
            await act("end_peek")
        else:
            if g["pendingPower"] == "investigate":
                others = [o for o in others if o not in g["investigatedIds"]]
            await act("use_power", {"targetId": random.choice(others)})


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("room")
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--url", default="http://127.0.0.1:3001")
    parser.add_argument("--delay", type=float, default=0.8)
    args = parser.parse_args()
    await asyncio.gather(
        *(run_bot(args.url, args.room.upper(), f"Bot{i + 1}", args.delay) for i in range(args.count))
    )


if __name__ == "__main__":
    asyncio.run(main())
