# CS-5337-Pluggable-Game-Engine-as-a-Discord-Activity

A Secret Hitler game that runs as a Discord Activity. Based on [discord/getting-started-activity](https://github.com/discord/getting-started-activity).

- `client/`: frontend (Vite + React + TypeScript, `@discord/embedded-app-sdk`)
- `server/`: backend (Python 3.9+, FastAPI). It has four modules: gateway / login / lobby / game_core
- `assets/imgs/`: game image assets
- `docs/`: project description and rules (`docs/Secret_Hitler_Rules_CN.md`, which follows the official rules)
- **Full system guide**: [English](docs/System_Guide_EN.md) · [中文](docs/系统运行说明.md)
- **Deploying to a CentOS server** (中文): [docs/部署指南_CentOS.md](docs/部署指南_CentOS.md)
- **Code structure & technical guide** (beginner-friendly): [English](docs/Code_Structure_EN.md) · [中文](docs/代码结构与技术说明.md)

## Setup

```bash
cp .env.example .env          # fill in the Discord Client ID / Secret

# Backend
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Frontend
cd ../client
npm install
```

`.env` settings:

| Variable | Description |
| --- | --- |
| `VITE_DISCORD_CLIENT_ID` | Discord application Client ID (used by the frontend and the backend) |
| `DISCORD_CLIENT_SECRET` | Discord application Client Secret (backend only) |
| `ALLOW_DEV_LOGIN` | `true` lets you log in with just a nickname in a normal browser. **Local testing only; turn it off in production** |
| `HOST` / `PORT` | Backend listen address, default `127.0.0.1:3001` |

## Local development

Open two terminals:

```bash
# 1. Backend (port 3001)
cd server && .venv/bin/uvicorn app.main:app --port 3001 --reload

# 2. Frontend (port 5173; /api is proxied to 3001, including the WebSocket)
cd client && npm run dev
```

Open http://localhost:5173 in a browser. When `ALLOW_DEV_LOGIN=true`, you log in with a nickname.

### Bots

Bots run on the server. In the waiting room the host can click **+ Add bot** (or **Remove** on a bot), and when the host clicks **Start game** every empty seat up to the room's max players is filled with a bot automatically — e.g. a 6-player room with 3 people starts with 3 bots. A real player who joins a full room takes a bot's seat. Bot think time is set by `BOT_DELAY_SECONDS` (default 1.2).

The old external bot script still works for testing over real WebSocket connections:

```bash
cd server && .venv/bin/python -m scripts.bots ROOMCODE --count 6
```

### Tests

```bash
cd server && .venv/bin/pytest -q       # rules engine + gateway
cd client && npm run build             # type check + build
```

## Running inside Discord

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an application and enable Activities.
2. Under OAuth2, add the Redirect `https://127.0.0.1`.
3. Expose the frontend dev server with a public tunnel, e.g. `cloudflared tunnel --url http://localhost:5173`.
4. Under Activities → URL Mappings, map `/` to the tunnel domain (without `https://`).
5. Start an Activity in a Discord voice channel and choose this app.

## Production deployment

```bash
cd client && npm run build                     # outputs client/dist
cd ../server && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 3001
```

When `client/dist` exists, the backend serves the frontend pages too, so you only run one process.

Step-by-step server setup (CentOS, systemd, Nginx, HTTPS): [docs/部署指南_CentOS.md](docs/部署指南_CentOS.md).

## Adding a new game

`server/app/game_core/base.py` defines the `GameEngine` interface. Implement a subclass and register it in `GAME_REGISTRY` in `server/app/game_core/registry.py`. The lobby and gateway talk to games only through this interface.
