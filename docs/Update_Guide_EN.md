# Secret Hitler Discord Activity · Update Guide

This guide explains how to update the frontend and backend of an already-deployed instance. It assumes the app was set up on a CentOS cloud server following [`部署指南_CentOS.md`](部署指南_CentOS.md) (Chinese): the code lives on the server, the frontend is built on the server, and the whole app runs as a single systemd service.

In short: **`git pull` → rebuild the frontend if it changed → reinstall Python deps if they changed → `systemctl restart killhitler`**.

---

## 1. How the deployed app is laid out

| Item | Location / value |
| --- | --- |
| Code | `/opt/killhitler` |
| Frontend source | `/opt/killhitler/client` |
| Frontend build output | `/opt/killhitler/client/dist` (served by the backend process) |
| Backend source | `/opt/killhitler/server` |
| Python environment | `/opt/killhitler/server/.venv` |
| Config | `/opt/killhitler/.env` (server-only, gitignored) |
| systemd service | `killhitler` (uvicorn on `127.0.0.1:3001`) |

Because the backend serves the frontend from `client/dist`, there is only **one** service to manage. There is no Docker and no separate frontend process.

---

## 2. Where updates come from

Edit and commit your changes locally, push them to the repository, then pull them on the server:

```bash
# on your local machine
git add -A && git commit -m "describe the change"
git push
```

```bash
# on the server
cd /opt/killhitler && git pull
```

`git pull` never touches `.env`, because it is listed in `.gitignore`.

---

## 3. Full update (frontend and backend both changed)

```bash
cd /opt/killhitler && git pull
cd client && npm ci && npm run build
cd ../server && uv pip install --python .venv -r requirements.txt
systemctl restart killhitler
```

---

## 4. Update by scope

Run only the steps that apply to what changed. This keeps updates fast.

| What changed | Commands | Notes |
| --- | --- | --- |
| **Frontend only** (`client/`) | `git pull` → `cd client && npm run build` → `systemctl restart killhitler` | Skip the Python dependency step |
| **Backend only** (`server/`) | `git pull` → `cd server && uv pip install --python .venv -r requirements.txt` → `systemctl restart killhitler` | Skip the frontend build |
| **Both** | The full sequence in section 3 | — |

Two shortcuts that are safe to use:

- **`npm ci` is only needed when dependencies changed.** It deletes `node_modules` and reinstalls everything from `package-lock.json`. If only `package.json` / `package-lock.json` changed, use it; for a normal code change, `npm run build` alone is enough and much faster.
- **The Python install step is idempotent.** When `requirements.txt` didn't change, `uv pip install -r requirements.txt` just reports that everything is already installed. It is safe to keep, so leave it in if you're unsure.

---

## 5. What each step does

| Step | Purpose |
| --- | --- |
| `git pull` | Fetch the latest code |
| `npm run build` | Type-check the frontend and rebuild `client/dist` (TypeScript + Vite) |
| `uv pip install -r requirements.txt` | Install or update backend dependencies in the `.venv` |
| `systemctl restart killhitler` | Reload the backend process so it picks up new code and dependencies |

---

## 6. Important notes

1. **Restarting clears all in-memory state.** Rooms, sessions and in-progress games are lost, and players must reopen the Activity and log in again. Update when nobody is playing.
2. **Keep it a single process.** Never add `--workers` or run a second instance — rooms and games live in one process's memory, so multiple processes make players unable to see each other.
3. **A Client ID change requires a frontend rebuild.** `VITE_DISCORD_CLIENT_ID` is written into `client/dist` at build time. If you change it in `.env`, rebuild the frontend before restarting.
4. **Verify after every update:**
   ```bash
   systemctl status killhitler        # active (running)
   curl http://127.0.0.1:3001/api/health   # {"ok":true}
   ```
   Or open `https://your-domain/api/health` in a browser.

---

## 7. Rollback

If a new version misbehaves, go back to the previous commit and rebuild:

```bash
cd /opt/killhitler && git checkout <previous-commit-or-tag>
cd client && npm ci && npm run build
cd ../server && uv pip install --python .venv -r requirements.txt
systemctl restart killhitler
```

To see recent commits: `git log --oneline -10`.

---

## 8. Quick reference

| Operation | Command |
| --- | --- |
| Update everything | `cd /opt/killhitler && git pull && cd client && npm ci && npm run build && cd ../server && uv pip install --python .venv -r requirements.txt && systemctl restart killhitler` |
| Update frontend only | `cd /opt/killhitler && git pull && cd client && npm run build && systemctl restart killhitler` |
| Update backend only | `cd /opt/killhitler && git pull && cd server && uv pip install --python .venv -r requirements.txt && systemctl restart killhitler` |
| Service status | `systemctl status killhitler` |
| Live logs | `journalctl -u killhitler -f` |
| Restart / stop | `systemctl restart killhitler` / `systemctl stop killhitler` |
