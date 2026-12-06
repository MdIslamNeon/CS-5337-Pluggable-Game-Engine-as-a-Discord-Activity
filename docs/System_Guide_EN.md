# Secret Hitler Discord Activity · System Guide

This guide covers the system's components, requirements, how to start it, how to play, the communication protocol, and common problems. For a quick start, sections 3 and 4 are enough.

(中文版：[`系统运行说明.md`](系统运行说明.md))

---

## 1. System overview

```
 ┌──────────────────────── Discord client / regular browser ──────────────────┐
 │  client (Vite + React + TS)                                                 │
 │  Login → Lobby → Waiting room → Game                                        │
 └───────────────┬───────────────────────────────┬─────────────────────────────┘
                 │ HTTPS  /api/*                 │ WebSocket  /api/ws?token=...
 ┌───────────────▼───────────────────────────────▼─────────────────────────────┐
 │  server (Python + FastAPI, single process)                                  │
 │                                                                            │
 │  gateway   HTTP routes + WebSocket connections, message dispatch,          │
 │     │      grace period for reconnects                                     │
 │     ├── login      Discord OAuth code exchange, session tokens, dev login  │
 │     ├── lobby      create/join/leave rooms, room list, start/restart game  │
 │     └── game_core  pluggable engine interface + Secret Hitler rules        │
 └────────────────────────────────────────────────────────────────────────────┘
```

| Path | Contents |
| --- | --- |
| `client/src/screens/` | The four screens: `LoginScreen`, `LobbyScreen`, `WaitingRoom`, `GameScreen` |
| `client/src/net/` | `auth.ts` login (Discord SDK / dev login); `socket.ts` WebSocket (auto-reconnect + heartbeat) |
| `server/app/gateway/` | `http.py` HTTP endpoints; `ws.py` WebSocket gateway |
| `server/app/login/` | Login and sessions |
| `server/app/lobby/` | Room management |
| `server/app/game_core/` | `base.py` engine interface; `registry.py` game registry; `secret_hitler/` rules |
| `server/scripts/bots.py` | Bots for local testing |
| `server/tests/` | Backend tests |
| `assets/imgs/` | Game images (the frontend imports them via the `@assets` alias) |

**Important: all state (sessions, rooms, games) lives in the backend process's memory.** Restarting the backend clears every room and logs everyone out, so players must log in again. For the same reason, the backend must run as a **single process**: no multiple workers or load-balanced instances.

---

## 2. Requirements

| Dependency | Version |
| --- | --- |
| Python | 3.9 or later (the code is 3.9-compatible) |
| Node.js | 18 or later (required by Vite 6) |
| Browser | Current Chrome / Edge / Safari, or the Discord desktop app |

---

## 3. Installation and configuration

```bash
# 1. Config file (in the project root)
cp .env.example .env

# 2. Backend dependencies
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt     # production only needs requirements.txt

# 3. Frontend dependencies
cd ../client
npm install
```

`.env` settings (the frontend and backend both read it from the project root):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_DISCORD_CLIENT_ID` | – | Discord application Client ID, used by the frontend and the backend |
| `DISCORD_CLIENT_SECRET` | – | Discord application Client Secret. **Backend only; never expose it** |
| `ALLOW_DEV_LOGIN` | `false` | When `true`, players can log in with only a nickname in a regular browser. **Local testing only; must be off in production** (`.env.example` sets it to `true` for convenience) |
| `HOST` | `127.0.0.1` | Backend listen address |
| `PORT` | `3001` | Backend listen port |

Built-in values (`server/app/config.py`): sessions last 24 hours. A disconnected player's seat in a room is held for 30 seconds. During a game, players keep their seat until the game ends.

---

## 4. Starting the system

### 4.1 Local development (regular browser)

Set `ALLOW_DEV_LOGIN=true` in `.env`, then open two terminals:

```bash
# Terminal 1: backend, port 3001
cd server
.venv/bin/uvicorn app.main:app --port 3001 --reload

# Terminal 2: frontend, port 5173 (/api and the WebSocket are proxied to 3001)
cd client
npm run dev
```

Open http://localhost:5173 and log in with a nickname.

- **Several players:** each browser tab is a separate player (the login is stored in `sessionStorage`, which is per tab).
- **Testing alone:** fill the seats with bots, see 4.2.

To check that the backend is up:

```bash
curl http://localhost:3001/api/health      # returns {"ok":true}
```

### 4.2 Filling seats with bots

Bots run inside the server; no extra process is needed:

- In the waiting room, the host can click **+ Add bot** on an empty seat, or **Remove** under a bot.
- The host can click "Start game" at any time: every empty seat up to the room's player count is **filled with a bot automatically**. For example, a 6-player room with 3 people starts with 3 bots.
- A real player joining a full room that contains bots takes a bot's seat.
- Bots only use information their own role is allowed to know. Their think time is set by `BOT_DELAY_SECONDS` (default 1.2 s).

The old external bot script still works for testing over real WebSocket connections. Create a room, note the room code in the top-right corner (e.g. `KMF35`), then run:

```bash
cd server
.venv/bin/python -m scripts.bots KMF35 --count 6
```

Options: `--count` number of bots (default 4), `--delay` seconds between moves (default 0.8), `--url` backend address (default `http://127.0.0.1:3001`). These external bots make random legal moves and require `ALLOW_DEV_LOGIN=true`.

### 4.3 Running inside Discord

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an application and enable **Activities**.
2. On the **OAuth2** page, copy the Client ID and Client Secret into `.env`, and add `https://127.0.0.1` under Redirects.
3. Start the frontend and backend as in 4.1.
4. Expose the frontend through a public tunnel, for example:
   ```bash
   cloudflared tunnel --url http://localhost:5173
   ```
   (`vite.config.ts` already allows `*.trycloudflare.com`.)
5. Under **Activities → URL Mappings**, map `/` to the tunnel domain (without `https://`).
6. Start an Activity in a Discord voice channel and choose this app.

Inside Discord, the frontend logs in automatically through Discord (`authorize` → backend exchanges the code for a token → `authenticate`), with no nickname prompt. The room list only shows rooms in the same voice channel.

### 4.4 Production deployment

```bash
cd client && npm run build                        # outputs client/dist
cd ../server
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 3001
```

When `client/dist` exists, the backend also serves the frontend, so this one process is all you run. Put an HTTPS reverse proxy in front of it (Nginx / Caddy / Cloudflare Tunnel). **The proxy must support WebSocket** (forward the `Upgrade` / `Connection` headers). Then point the Discord URL Mapping at that HTTPS domain.

Deployment checklist:

- [ ] `ALLOW_DEV_LOGIN=false`
- [ ] `DISCORD_CLIENT_SECRET` is set and not committed to git (`.env` is in `.gitignore`)
- [ ] Only **one** backend process is running (don't add `--workers`)
- [ ] The reverse proxy has WebSocket support turned on

For a full step-by-step setup on a CentOS cloud server (systemd, Nginx, HTTPS certificate, SELinux / firewall), see [部署指南_CentOS.md](部署指南_CentOS.md) (Chinese).

---

## 5. How to play

1. **Log in:** automatic inside Discord; enter a nickname in a browser (dev mode).
2. **Lobby:** create a room (optional name, player limit 5–10), or join by entering a room code or clicking a room in the list.
3. **Waiting room:** once 5 or more players have joined, the host clicks "Start game".
4. **Game:** click "我的身份" (My Role) on the right to see your role card, then follow the prompts:
   - The President **nominates a Chancellor** → everyone votes **Ja! / Nein** → the President discards 1 of 3 policies → the Chancellor discards 1 of 2 and enacts the other
   - Fascist policies trigger presidential powers: Investigate Loyalty, Special Election, Policy Peek (top 3 cards), Execution
   - **Veto power** unlocks after 5 Fascist policies
5. **Game over:** the winner and everyone's role are shown. The host clicks "返回房间，再来一局" (Back to room, play again).

Full rules: `docs/Secret_Hitler_Rules_CN.md`. The game follows the official rules: an executed player's role is not revealed, each player can be investigated only once, and veto power is included.

Disconnects: the frontend reconnects automatically and returns the player to their room or game.

---

## 6. Interfaces

### 6.1 HTTP (prefix `/api`)

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/health` | – | Health check |
| GET | `/config` | – | Public config `{allowDevLogin}` |
| POST | `/auth/discord` | – | `{code}` → `{accessToken, sessionToken, user}` |
| POST | `/auth/dev` | – | `{name}` → `{sessionToken, user}` (dev login must be enabled) |
| GET | `/auth/me` | Bearer | Current user |
| GET | `/games` | – | Registered game types and their player ranges |
| GET | `/lobby/rooms?channelId=` | Bearer | Room list |

Auth: request header `Authorization: Bearer <sessionToken>`.

### 6.2 WebSocket

URL: `/api/ws?token=<sessionToken>&channelId=<voice channel ID>`. If the token is invalid, the server closes the connection with code 1008.

Every message has the form `{"type": string, "data": {...}}`.

**Client → server**

| type | data | Description |
| --- | --- | --- |
| `ping` | – | Heartbeat |
| `lobby.list` | – | Refresh the room list |
| `lobby.create` | `{name, maxPlayers, gameType?}` | Create a room (`gameType` defaults to `secret_hitler`) |
| `lobby.join` | `{roomId}` | Join a room |
| `lobby.leave` | – | Leave the room |
| `room.start` | – | Start the game (host only; empty seats are filled with bots) |
| `room.addBot` | – | Add a bot (host only, waiting room) |
| `room.removeBot` | `{botId}` | Remove a bot (host only, waiting room) |
| `room.reset` | – | Return to the waiting room after a game ends (host only) |
| `game.action` | `{action, payload}` | Game move, see the table below |

**Server → client**

| type | Description |
| --- | --- |
| `session` | Connected; includes the current user |
| `lobby.rooms` | Room list |
| `room.state` | Room details + game state from this player's point of view (each player receives only what they're allowed to see) |
| `error` | Why an action failed; the frontend shows it as a notice |
| `pong` | Heartbeat reply |

**Secret Hitler game actions (`game.action`)**

| action | payload | Who / when |
| --- | --- | --- |
| `nominate` | `{targetId}` | President, nomination phase |
| `vote` | `{ja: true/false}` | Living players, election phase |
| `discard` | `{index}` | President (discard 1 of 3) / Chancellor (discard 1 of 2) |
| `propose_veto` | – | Chancellor, after veto unlocks |
| `veto_response` | `{accept: true/false}` | President, answering a veto proposal |
| `use_power` | `{targetId}` | President: investigate / special election / execute |
| `end_peek` | – | President, confirming after the policy peek |

---

## 7. Tests

```bash
cd server && .venv/bin/pytest -q     # rules engine + gateway tests
cd client && npm run build           # TypeScript type check + build
```

---

## 8. Adding a new game

1. Create a directory under `server/app/game_core/` and implement a subclass of `GameEngine` from `base.py` (set `game_type`, `min_players`, `max_players`; implement `handle_action`, `view_for`, etc.).
2. Register it in `GAME_REGISTRY` in `registry.py`.
3. Add a game screen on the frontend, and pass the new `gameType` when creating a room.

The lobby and gateway talk to games only through the `GameEngine` interface, so they need no changes.

---

## 9. Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| Frontend says "无法连接服务器" (cannot connect to server) | The backend isn't running or isn't on port 3001. Check `curl localhost:3001/api/health` |
| No nickname login box in the browser | `ALLOW_DEV_LOGIN` in `.env` isn't `true`. Restart the backend after changing it |
| "登录已失效，请重新登录" (session expired, log in again) | The backend restarted (sessions are in memory) or 24 hours passed. Log in again |
| Rooms disappear after a backend restart | Expected: rooms are kept in memory |
| `pytest` fails with `incompatible architecture (have 'x86_64', need 'arm64')` | `.venv` was installed from a terminal running on a different CPU architecture (e.g. under Rosetta). Reinstall with `.venv/bin/pip install --force-reinstall --no-cache-dir -r requirements-dev.txt` |
| `npm run dev` port already in use | Another program is using 5173. Check with `lsof -nP -iTCP:5173 -sTCP:LISTEN`, or run `npm run dev -- --port 5180` |
| Browser console shows the HMR WebSocket failing locally | `vite.config.ts` sets the HMR port to 443 for the Discord tunnel, so hot reload doesn't work over a direct local connection. Refresh the page instead; the game isn't affected |
| Blank screen / won't load inside Discord | Check that the URL Mapping points at the current tunnel domain (cloudflared gives a new domain on each restart), and that the Client ID is correct |
| Discord login fails | Check `DISCORD_CLIENT_SECRET` and that the OAuth2 Redirect has been added |
| Commands fail with `Operation not permitted` (macOS) | The terminal lacks access to the Documents folder. System Settings → Privacy & Security → Files and Folders / Full Disk Access, allow the terminal, then quit it completely and reopen it |
