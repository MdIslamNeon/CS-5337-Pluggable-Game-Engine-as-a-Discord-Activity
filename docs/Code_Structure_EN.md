# Code Structure & Technical Guide

This guide explains **how the code is organized and how the pieces talk to each other**. It is written for someone who has just started frontend work: every technology and concept is explained the first time it appears.

- To install, run, or deploy the project, see the [System Guide](System_Guide_EN.md).
- For the game rules, see [Secret_Hitler_Rules_CN.md](Secret_Hitler_Rules_CN.md).
- 中文版：[代码结构与技术说明.md](代码结构与技术说明.md)

---

## Contents

1. [The big picture in one minute](#1-the-big-picture-in-one-minute)
2. [Tech stack: what each tool is and why we use it](#2-tech-stack)
3. [Directory map](#3-directory-map)
4. [Concepts you need before reading the code](#4-concepts-you-need-before-reading-the-code)
5. [Frontend walkthrough (`client/`)](#5-frontend-walkthrough-client)
6. [Backend walkthrough (`server/`)](#6-backend-walkthrough-server)
7. [End to end: what happens when you click "Ja!"](#7-end-to-end-what-happens-when-you-click-ja)
8. [Key design decisions](#8-key-design-decisions)
9. [Common tasks: where do I change things?](#9-common-tasks-where-do-i-change-things)
10. [Testing and debugging](#10-testing-and-debugging)
11. [Glossary](#11-glossary)

---

## 1. The big picture in one minute

The project is an online version of the board game *Secret Hitler*. It runs inside Discord as an **Activity** (a web page Discord shows in a voice channel) or in a normal browser.

It has two halves:

| Half | Folder | Language | Its job, in one sentence |
| --- | --- | --- | --- |
| **Frontend** (client) | `client/` | TypeScript + React | Draws the screens and sends the player's clicks to the server. |
| **Backend** (server) | `server/` | Python + FastAPI | Acts as the referee: it holds the real game state, checks every move, and tells each player what they are allowed to see. |

A useful analogy: the **backend is the referee holding all the cards**, and each **frontend is a player's window** onto the table. The frontend never decides anything about the game; it only shows what the server sent and asks the server to do things.

```
 Player's browser / Discord                         Server (one Python process)
┌───────────────────────────┐   HTTP (login)     ┌──────────────────────────────────┐
│  React app                │ ─────────────────▶ │  gateway/http.py                 │
│  LoginScreen              │                    │      │                           │
│  LobbyScreen              │   WebSocket        │  gateway/ws.py  ◀── all live      │
│  WaitingRoom              │ ◀════════════════▶ │      │              messages     │
│  GameScreen               │   (always open)    │      ├─ login/     who are you?  │
└───────────────────────────┘                    │      ├─ lobby/     rooms         │
                                                 │      └─ game_core/ game rules    │
                                                 └──────────────────────────────────┘
```

There are two ways to talk to the server:

- **HTTP** is used only for **logging in**. It works like a letter: you ask once and get one answer back.
- A **WebSocket** is used for **everything else** (rooms, game moves). It works like a phone call: the line stays open, so the server can push updates to you at any moment, for example "another player just voted".

---

## 2. Tech stack

### Frontend

| Tool | What it is | Why we use it here |
| --- | --- | --- |
| **TypeScript** | JavaScript plus *types*: you declare what shape your data has, and the editor catches mistakes before you run anything. | Game data has many fields (`phase`, `presidentId`, …). Types stop typos like `game.presidntId`. |
| **React 18** | A library for building UIs out of **components** (functions that return HTML-like markup). When the data changes, React redraws the affected parts for you. | We never touch the DOM by hand. We describe "given this state, the screen looks like this". |
| **Vite 6** | A dev server and build tool. `npm run dev` serves the app with instant reload; `npm run build` bundles it into static files in `client/dist`. | Fast, and needs almost no configuration. |
| **@discord/embedded-app-sdk** | Discord's official library for Activities. | Used only for logging in through Discord. |
| **Plain CSS** (`styles.css`) | One global stylesheet. | The UI is small enough that we don't need a CSS framework. |

### Backend

| Tool | What it is | Why we use it here |
| --- | --- | --- |
| **Python 3.9+** | — | Easy to read; the game rules are mostly `if` statements and lists. |
| **FastAPI** | A web framework. You write normal Python functions and decorate them with `@router.get("/path")`, and they become HTTP endpoints. It also supports WebSockets. | Little code is needed, and it has built-in `async` and request validation. |
| **Uvicorn** | The program that actually runs the FastAPI app and listens on a port. | The standard server for FastAPI. |
| **Pydantic** | Validates incoming JSON against a class (used through FastAPI). | `DiscordLoginBody(code: str)` rejects bad requests automatically. |
| **httpx** | An HTTP client: lets the *server* call other websites. | Used to call Discord's API during login. |
| **python-dotenv** | Reads the `.env` file into environment variables. | Keeps secrets out of the code. |
| **pytest** | The test runner. | `server/tests/` |

---

## 3. Directory map

Only the files you will actually edit are listed. `node_modules/`, `.venv/` and `client/dist/` are generated, so never edit them by hand.

```
.
├── .env.example            Template for .env (Discord keys, dev login switch)
├── assets/imgs/            All game art (boards, cards, portraits). Frontend imports it as "@assets/..."
│   └── index.ts            Maps portrait keys ("p1".."p10") to portrait images
│
├── client/                 ───────── FRONTEND ─────────
│   ├── index.html          The single HTML page; React mounts into <div id="root">
│   ├── package.json        npm dependencies and scripts (dev / build / typecheck)
│   ├── tsconfig.json       TypeScript settings (strict mode, "@assets" path alias)
│   ├── vite.config.ts      Dev server: proxies /api to the backend on port 3001
│   ├── public/             Files copied as-is (favicon)
│   └── src/
│       ├── main.tsx        Entry point: starts React
│       ├── App.tsx         Top-level component: login → connect → pick which screen to show
│       ├── store.ts        Shared app state (React Context) + the useApp() hook
│       ├── types.ts        TypeScript types that mirror the JSON the server sends
│       ├── assets.ts       Imports every image and exports easy lookups (policyCard, roleCard…)
│       ├── styles.css      All styling
│       ├── net/            Talking to the server
│       │   ├── auth.ts     Login: Discord login or dev (nickname) login
│       │   └── socket.ts   GameSocket class: WebSocket with auto-reconnect and heartbeat
│       ├── screens/        One file per full page
│       │   ├── LoginScreen.tsx
│       │   ├── LobbyScreen.tsx     Create / join / list rooms
│       │   ├── WaitingRoom.tsx     Player list, "Start game"
│       │   └── GameScreen.tsx      The game table (+ role card, log, game-over panel)
│       └── components/     Pieces used inside GameScreen
│           ├── Boards.tsx          Liberal/Fascist boards, policy cards, election tracker
│           ├── PlayerSeats.tsx     The row of players (portraits, badges, votes)
│           └── ActionPanel.tsx     "What should I do now?" panel: buttons for the current phase
│
├── server/                 ───────── BACKEND ─────────
│   ├── requirements.txt    Python dependencies (requirements-dev.txt adds pytest etc.)
│   ├── app/
│   │   ├── main.py         Creates the FastAPI app and wires all modules together
│   │   ├── config.py       Settings read from .env (ports, secrets, timeouts)
│   │   ├── gateway/        "Front door": all traffic comes in here
│   │   │   ├── http.py     HTTP endpoints: /api/health, /api/auth/*, /api/lobby/rooms…
│   │   │   └── ws.py       WebSocket: connections, message routing, broadcasting
│   │   ├── login/          Who is this user?
│   │   │   ├── models.py   User data class
│   │   │   └── service.py  Discord OAuth, dev login, session tokens
│   │   ├── lobby/
│   │   │   └── service.py  Rooms: create / join / leave / start / reset
│   │   └── game_core/      The pluggable game engine
│   │       ├── base.py     GameEngine interface every game must implement
│   │       ├── registry.py List of installed games ("secret_hitler" → class)
│   │       └── secret_hitler/
│   │           ├── constants.py  Enums (Role, Phase, Power…) and rule tables
│   │           └── engine.py     The full rules of Secret Hitler
│   ├── scripts/bots.py     Bots that join a room and play random legal moves
│   └── tests/              pytest tests (rules engine + full WebSocket flow)
│
└── docs/                   Documentation (you are here)
```

**How the folders depend on each other (backend):**

```
main.py ──▶ gateway ──▶ lobby ──▶ game_core
              │                     ▲
              └──▶ login            │  lobby only uses the GameEngine interface,
                                    │  never Secret Hitler directly
```

Arrows point in one direction only. `game_core` knows nothing about networking or rooms. That is what makes it "pluggable".

---

## 4. Concepts you need before reading the code

### 4.1 React basics (frontend)

**Component**: a function that returns JSX (HTML-like syntax inside TypeScript). The first letter is capitalized.

```tsx
function Greeting({ name }: { name: string }) {   // { name } are the "props" (inputs)
  return <p>Hello, {name}!</p>;                   // {…} inserts a JS value
}
// used as: <Greeting name="Alice" />
```

**Props**: the inputs passed to a component, like function arguments. `<Boards game={game} />` passes `game` into `Boards`.

**State (`useState`)**: data that belongs to a component and can change. When you call the setter, React redraws the component.

```tsx
const [showRole, setShowRole] = useState(false);   // GameScreen.tsx
<button onClick={() => setShowRole(v => !v)}>…</button>
```

**`useEffect`**: "run this code after drawing, and again whenever these values change". We use it for side effects such as opening the WebSocket (in `App.tsx`) or scrolling the log (in `GameScreen.tsx`). The function it returns is the cleanup, which runs when the component goes away.

**`useMemo`**: caches a computed value until its inputs change.

**Context (`useContext`)**: a way to share data with *every* component below a point without passing props through each layer. Our app puts the whole app state into a context in `App.tsx`, and any component reads it with `useApp()` (in `store.ts`).

**Conditional rendering**: `{cond && <X/>}` shows `X` only if `cond` is true. `cond ? <A/> : <B/>` picks one.

**Lists**: `items.map(item => <li key={item.id}>…</li>)`. The `key` helps React track which item is which.

### 4.2 TypeScript basics

```ts
interface User { id: string; name: string; avatar: string; is_dev: boolean; }
type Phase = 'nomination' | 'election' | …;   // only these exact strings are allowed
let chancellorId: string | null;              // a string, or null
game.me!.role                                 // "!" = "trust me, this is not null"
```

`types.ts` defines a type for every JSON object the server sends. If the server adds a field, add it there too.

### 4.3 Network basics

| Term | Meaning |
| --- | --- |
| **HTTP request** | One question, one answer. `fetch('/api/auth/me')` in the browser. |
| **JSON** | The text format all our messages use: `{"type": "lobby.join", "data": {"roomId": "KMF35"}}` |
| **WebSocket** | A connection that stays open. Either side can send a message at any time. |
| **Proxy** | During development, the frontend runs on port 5173 and the backend on port 3001. Vite forwards every `/api/...` request (WebSockets included) from 5173 to 3001, so the browser thinks it is all one site. Configured in `vite.config.ts`. |
| **Session token** | A long random string the server gives you at login. You send it with every request (`Authorization: Bearer <token>` header, or `?token=` on the WebSocket) to prove who you are. |

### 4.4 Python basics used in the backend

| Thing | Meaning |
| --- | --- |
| `@dataclass` | A class that is mostly data. Python writes `__init__` for you. `frozen=True` makes it read-only. |
| `Enum` | A fixed set of named values: `Phase.ELECTION`. Our enums also inherit `str`, so they turn into plain strings in JSON. |
| `async def` / `await` | Asynchronous code: while one player's socket is waiting, the server can serve others. Every function that sends over the network is `async`. |
| `Optional[X]` | `X` or `None`. |
| `raise SomeError("msg")` | How the backend rejects a move. The message ends up as a red toast on the player's screen. |

---

## 5. Frontend walkthrough (`client/`)

### 5.1 Startup order

```
index.html  ──loads──▶  src/main.tsx  ──renders──▶  <App/>  (src/App.tsx)
```

`main.tsx` is 10 lines long: it imports `styles.css` and renders `<App />` into `<div id="root">`.

### 5.2 `App.tsx`: the conductor

`App.tsx` contains two components:

**`App`** holds one piece of state, `session` (who is logged in).
- No session → show `<LoginScreen onLogin={setSession} />`.
- Session exists → show `<Connected session={…} />`.

**`Connected`** does three things:

1. **Opens the WebSocket.** It creates a `GameSocket` and subscribes to messages in a `useEffect`.
2. **Stores what the server sends** in one state object:

   ```ts
   interface AppState {
     user: User;              // me
     connected: boolean;      // is the WebSocket open?
     rooms: RoomSummary[];    // the lobby list
     room: RoomDetail | null; // the room I'm in (null = in the lobby)
     game: GameView | null;   // the game in that room (null = not started)
   }
   ```

   | Server message | What `Connected` does |
   | --- | --- |
   | `session` | set `user` |
   | `lobby.rooms` | set `rooms` |
   | `room.state` | set `room` and `game` |
   | `error` | show a toast for 4 seconds |

3. **Chooses which screen to show from that state.** There is no router; the screen is fully determined by the data:

   ```ts
   if (!state.room)      screen = <LobbyScreen />;   // not in a room
   else if (!state.game) screen = <WaitingRoom />;   // in a room, game not started
   else                  screen = <GameScreen />;    // game running or finished
   ```

   This is why "leaving a room" needs no navigation code. The server sends `room.state` with `room: null`, and the lobby appears by itself.

It also puts `state` plus three helper functions into the context:

| Helper | What it does | Example |
| --- | --- | --- |
| `send(msg)` | Send any message over the WebSocket | `send({ type: 'room.start' })` |
| `act(action, payload)` | Shortcut for a game move (`game.action`) | `act('vote', { ja: true })` |
| `logout()` | Close the socket and go back to login | |

Any screen or component gets all of this with one line:

```ts
const { user, room, game, send, act } = useApp();
```

### 5.3 `net/`: talking to the server

**`auth.ts`** (login over HTTP)

- `isEmbedded`: true when running inside Discord (the URL has `?frame_id=`).
- `discordLogin()`: in Discord, asks Discord for a one-time `code` → sends it to `POST /api/auth/discord` → receives a `sessionToken`.
- `devLogin(name)`: in a normal browser (only if `ALLOW_DEV_LOGIN=true`), sends a nickname to `POST /api/auth/dev`. The session is saved in `sessionStorage`, which is **per tab**, so each tab is a different player.
- `restoreDevSession()`: after a page refresh, reuses the saved token if it is still valid.

**`socket.ts`** (the `GameSocket` class)

- `connect()` opens `ws(s)://<host>/api/ws?token=…&channelId=…`.
- **Heartbeat:** sends `ping` every 25 s so proxies don't drop an idle connection.
- **Auto-reconnect:** if the connection drops, it retries after 1 s, 2 s, 4 s … up to 10 s.
- `onMessage(fn)` / `onStatus(fn)` register listeners. Each returns an "unsubscribe" function, which `App.tsx` calls during cleanup.
- `send(msg)` silently does nothing while disconnected.

### 5.4 `screens/`: one component per page

| File | Shown when | Main contents | Messages it sends |
| --- | --- | --- | --- |
| `LoginScreen.tsx` | not logged in | Cover image; auto Discord login, or nickname form | (HTTP only) |
| `LobbyScreen.tsx` | `room === null` | "Create room" form, "join by code" form, room list | `lobby.create`, `lobby.join`, `lobby.list` |
| `WaitingRoom.tsx` | in a room, `game === null` | Room code, member list (host/offline tags), Start button (host only, needs ≥ 5 players) | `room.start`, `lobby.leave` |
| `GameScreen.tsx` | `game !== null` | Layout: `Boards` + `PlayerSeats` + `ActionPanel` (or `GameOver`) on the left; role card, investigation results, and game log on the right | `lobby.leave`, `room.reset` |

`GameScreen.tsx` also owns the **"selected player"** state. When the president needs to pick someone (to nominate, investigate, or execute), `selectableIds()` works out who may be clicked, `PlayerSeats` highlights those players, and `ActionPanel` shows a confirm button.

### 5.5 `components/`: building blocks of the game screen

| File | Job |
| --- | --- |
| `Boards.tsx` | Draws the two board images and places policy cards on them using absolute positions (percentages measured from the 1683×650 board image). Also shows the draw/discard pile counts and the election tracker. |
| `PlayerSeats.tsx` | One button per player: portrait, seat number, tags (President / Chancellor / Chancellor nominee / Term-limited / Voting · Voted), a ✕ for executed players, and the "thinking" or Ja/Nein icon. Buttons are only clickable when `selectable` contains that player. |
| `ActionPanel.tsx` | A big `switch (game.phase)`: for each phase it shows either "waiting for X…" or the controls for you (vote cards, policy cards to discard, veto buttons, power buttons). **This is the file to read to understand the game flow from the player's side.** |

### 5.6 Other frontend files

- **`types.ts`**: TypeScript copies of the server's JSON. `GameView` is the most important: it is everything one player can see about the game. `me` is `null` for spectators.
- **`assets.ts`**: imports every image once and exposes lookups such as `policyCard['fascist']`, `roleCard(role, seat)`, and `portrait('p3')`. Vite turns each import into a URL.
- **`styles.css`**: global CSS. Class names match the JSX (`.panel`, `.seat`, `.pickable`, `.toast`…).
- **`vite.config.ts`**: `envDir: '../'` (reads `.env` from the repo root; only variables starting with `VITE_` reach the browser), the `@assets` alias, and the `/api` proxy.

### 5.7 Frontend rule of thumb

> **Components never change game data themselves.** They call `send` / `act`, wait for the server's next `room.state`, and React redraws.

Example: when you vote, the vote card's highlight comes from `game.me.myVote`, which the server sends back. It is not set locally by the click.

---

## 6. Backend walkthrough (`server/`)

### 6.1 `main.py`: wiring

`create_app()` builds one instance of each service and connects them:

```python
login = LoginService(settings)        # sessions
lobby = LobbyService()                # rooms
hub   = GatewayHub(lobby, …)          # WebSocket hub
app.include_router(router)            # HTTP endpoints from gateway/http.py
@app.websocket("/api/ws")             # check token → hub.serve(ws, user, channelId)
app.mount("/", StaticFiles(client/dist))  # in production, also serve the built frontend
```

`create_app` takes optional arguments so tests can inject custom settings.

### 6.2 `config.py`

A frozen dataclass `Settings` read from `.env`: Discord ID/secret, `ALLOW_DEV_LOGIN`, host/port, session lifetime (24 h), and reconnect grace period (30 s).

### 6.3 `gateway/`: the front door

**`http.py`**: plain HTTP endpoints. `current_user` is a FastAPI *dependency*: any endpoint that declares `user: User = Depends(current_user)` automatically requires a valid `Authorization: Bearer` token.

**`ws.py`**: the heart of real-time play. It has two classes:

- **`ConnectionManager`** remembers which sockets belong to which user (one user can have several tabs) and can `send(user_id, message)`.
- **`GatewayHub`**:
  - `serve()` runs once per connection. It sends `session`, then either the room state (if you were already in a room, e.g. after a reconnect) or the room list, then loops on `receive_json()` → `dispatch()`.
  - `dispatch()` looks up the message `type` in a table:

    ```python
    "lobby.create": self._on_create,
    "lobby.join":   self._on_join,
    "room.start":   self._on_start,
    "game.action":  self._on_game_action,   # …
    ```

    If the handler raises `LobbyError` or `GameError`, the user gets an `error` message (shown as a toast).
  - **Broadcasting:** after any change, `broadcast_room(room)` sends a separate `room.state` to *each* member, built with `game.view_for(member_id)`. That way each player only receives what they are allowed to see.
  - **Disconnect grace:** when a user's last socket closes, they are marked offline and a 30 s timer starts (`_leave_later`). If they reconnect in time, the timer is cancelled. Players in a running game never lose their seat.

### 6.4 `login/`

- `models.py`: `User(id, name, avatar, is_dev)`. `avatar` is a portrait key like `"p3"`, picked from a hash of the user ID so it is stable.
- `service.py`:
  - `SessionStore`: a dictionary `token → (user, expires_at)` kept **in memory**.
  - `login_with_discord_code(code)`: exchanges the code with Discord (`/oauth2/token`), fetches `/users/@me`, and creates a session.
  - `dev_login(name)`: creates a fake user `dev-xxxx` (only if allowed).
  - `authenticate(token)`: token → `User`, or raises `LoginError`.

### 6.5 `lobby/service.py`

- **`Room`**: id (a 5-character code without the look-alike characters `O 0 I 1`), name, host, members (join order = seat order), and `game` (a `GameEngine` or `None`).
  - `status` is derived from the game: no game → `waiting`, game running → `playing`, game over → `finished`.
  - `summary()` / `detail()` turn a room into JSON for the frontend.
- **`LobbyService`** keeps `rooms` and `user_room` (which room each user is in), and provides:
  `create_room`, `join_room` (a full waiting room is rejected; joining a running game makes you a spectator), `leave_room` (an empty room is deleted; if the host leaves, the next member becomes host), `start_game` (host only), `back_to_room` (host only, after game over), and `game_action` (forwards the move to `room.game.handle_action`).

### 6.6 `game_core/`: the pluggable engine

**`base.py`** defines the contract every game must follow:

```python
class GameEngine(ABC):
    game_type: str          # e.g. "secret_hitler"
    min_players / max_players
    def handle_action(self, player_id, action, payload) -> None   # apply a move or raise GameError
    def view_for(self, player_id) -> dict                         # what this player may see
    is_over: bool
```

**`registry.py`** maps `"secret_hitler"` → `SecretHitlerGame`. The lobby creates games only through `create_game(game_type, players)`.

**`secret_hitler/constants.py`**: enums (`Role`, `Party`, `Policy`, `Phase`, `Power`), numbers from the rulebook (6 Liberal and 11 Fascist policies, 5 to win…), the role table by player count, and which presidential power sits on each Fascist board slot.

**`secret_hitler/engine.py`**: `SecretHitlerGame`. The engine is **pure**: no network, no timers, just data and rules, which makes it easy to test.

- `handle_action` checks that the game isn't over and the player is alive, then calls the method named `_act_<action>`, e.g. `"vote"` → `_act_vote`. Each `_act_*` method first checks the phase and who is acting (`_require_phase`, `_require_president`).
- The game is a **state machine** driven by `self.phase`:

```
            ┌───────────────────────────────────────────────────────────────┐
            ▼                                                               │
     NOMINATION ──nominate──▶ ELECTION ──vote fails──▶ (tracker +1) ────────┤
                                  │                    (3 fails: top policy │
                                  │ vote passes          enacted by chaos)  │
                                  ▼                                         │
                          PRESIDENT_DISCARD ──discard──▶ CHANCELLOR_DISCARD │
                                                          │        │        │
                                       propose_veto (≥5 F)│        │discard │
                                                          ▼        ▼        │
                                                  VETO_RESPONSE   policy enacted
                                                                  │        │
                                         Fascist slot has a power?│ no ────┘
                                                                  ▼
                                                        EXECUTIVE_ACTION ──use_power / end_peek──┘

   Any step can jump to GAME_OVER (5 Liberal / 6 Fascist policies, Hitler elected
   Chancellor after 3 Fascist policies, or Hitler executed).
```

- `view_for(player_id)` builds the JSON for one player and **hides secrets**:
  - Roles: you see your own role. Fascists see their team, and Hitler does too in 5–6 player games. Everyone sees all roles after the game ends.
  - `me.hand` (policy cards) is only filled for the president or chancellor while they are choosing.
  - `me.peek` is only filled for the president during Policy Peek.
  - `me.investigations` holds only *your own* investigation results.
  - Spectators get `me: null`.

---

## 7. End to end: what happens when you click "Ja!"

Follow one click through every layer:

| # | Where | What happens |
| --- | --- | --- |
| 1 | `ActionPanel.tsx`, `case 'election'` | The button's `onClick` calls `act('vote', { ja: true })`. |
| 2 | `App.tsx` (`act` helper) | Wraps it as `{type: 'game.action', data: {action: 'vote', payload: {ja: true}}}` and calls `socket.send`. |
| 3 | `socket.ts` | `JSON.stringify` and send over the open WebSocket. |
| 4 | Vite proxy (dev only) | Forwards from :5173 to :3001. |
| 5 | `ws.py` `serve()` loop | `receive_json()` → `dispatch()` → handler table → `_on_game_action`. |
| 6 | `lobby/service.py` `game_action()` | Finds your room and calls `room.game.handle_action(user.id, 'vote', {ja: True})`. |
| 7 | `engine.py` `_act_vote()` | Checks the phase is `ELECTION`, records the vote. If everyone has voted → `_resolve_election()` → the phase changes. An illegal move raises `GameError` instead. |
| 8 | `ws.py` `broadcast_room()` | For **each** member: `view_for(member_id)` → send `room.state`. |
| 9 | `App.tsx` `onMessage` | `case 'room.state'` → `setState({ room, game })`. |
| 10 | React | Redraws: your Ja card is highlighted (`me.myVote`), other players see a check instead of "thinking", and if the vote finished, everyone's `ActionPanel` moves to the next phase. |

If step 7 raised an error: `dispatch()` catches it → sends `{type: 'error'}` → `App.tsx` shows a toast.

---

## 8. Key design decisions

1. **The server is authoritative.** All rules run on the server, and the frontend only displays. A player who edits the frontend code still can't cheat, because the server rechecks every move and never sends hidden information (other players' roles, the draw pile order).
2. **One state object per player, always resent in full.** After every change, the server sends the complete `room.state` instead of small "diffs". This is simpler and can't drift out of sync. It is fine at this scale (at most 10 players).
3. **The screen is a function of the state.** There is no router, and screens don't remember where they were. After a refresh or reconnect, the server resends `room.state` and the right screen appears.
4. **Pluggable games.** Rooms, login, and the gateway only know the `GameEngine` interface. Adding a game means adding a class, not editing the lobby.
5. **Everything lives in memory.** There is no database. Restarting the server clears every room and session. For the same reason, the server must run as **one process**.

---

## 9. Common tasks: where do I change things?

| I want to… | Edit |
| --- | --- |
| Change text on a button or page | The matching file in `client/src/screens/` or `components/` |
| Change colors, sizes, layout | `client/src/styles.css` (find the class name used in the JSX) |
| Change or add an image | Put it in `assets/imgs/`, import it in `client/src/assets.ts` |
| Change what a player sees in a phase | `client/src/components/ActionPanel.tsx` |
| Change a game rule | `server/app/game_core/secret_hitler/engine.py` (+ add a test in `server/tests/test_secret_hitler.py`) |
| Change rule numbers (policy counts, role table, powers) | `server/app/game_core/secret_hitler/constants.py` |
| Change room behavior (size, codes, host transfer) | `server/app/lobby/service.py` |
| Change timeouts / settings | `server/app/config.py` or `.env` |

### Recipe A: add a new game action

Example: a hypothetical `"skip"` action for the president.

1. **Backend:** in `engine.py`, add a method named `_act_skip(self, actor, payload)`. `handle_action` finds it automatically by name. Start it with `self._require_phase(...)` and `self._require_president(actor.id)`, change the state, and call `self._log(...)`.
2. If the frontend needs new data, add it to the dict returned by `view_for()`.
3. **Frontend:** add the new field to `GameView` in `types.ts`.
4. In `ActionPanel.tsx`, add a button: `<button onClick={() => act('skip')}>Skip</button>`.
5. Add a test in `server/tests/test_secret_hitler.py`.

There is no need to touch `ws.py` or the lobby: every game move goes through the same `game.action` message.

### Recipe B: add a new non-game WebSocket message

Example: room chat.

1. In `ws.py`, add `"room.chat": self._on_chat` to `self._handlers` and write `async def _on_chat(self, user, data)`.
2. In `types.ts`, add the new message to `ClientMessage` (and to `ServerMessage` if the server sends something new).
3. In `App.tsx`, handle the new server message type in the `switch`.
4. Call `send({ type: 'room.chat', data: { … } })` from a component.

### Recipe C: add a whole new game

1. Create `server/app/game_core/<my_game>/` with a subclass of `GameEngine`.
2. Register it in `GAME_REGISTRY` in `registry.py`.
3. On the frontend, add a screen for it and choose it in `App.tsx` based on `game.gameType`. Pass `gameType` in `lobby.create`.

---

## 10. Testing and debugging

```bash
cd server && .venv/bin/pytest -q        # rules + full WebSocket flow
cd client && npm run typecheck          # TypeScript errors only
cd client && npm run build              # typecheck + production build
```

- `tests/test_secret_hitler.py` builds games with a fixed `seed`, so the shuffles are repeatable, and tests each rule. `test_random_games_always_terminate` plays many random games to make sure none get stuck.
- `tests/test_gateway.py` uses FastAPI's `TestClient` to log in, open WebSockets, create a room, and play, exactly as a browser would.

**Debugging tips for beginners**

- **See what the server sends:** open browser DevTools → *Network* → filter **WS** → click the `ws` request → *Messages*. Every `room.state` is listed there.
- **See the current state:** add `console.log(game)` in a component, or install the React DevTools extension.
- **Play alone:** create a room, then run `cd server && .venv/bin/python -m scripts.bots <ROOMCODE> --count 4`.
- **Several players by hand:** open several browser tabs (each tab is its own dev login).
- **Server logs** are printed in the terminal running uvicorn. `--reload` restarts it when you save, which also clears all rooms.

---

## 11. Glossary

| Term | Meaning in this project |
| --- | --- |
| Activity | A web app embedded in a Discord voice channel |
| Component | A React function that returns UI |
| Props | Inputs to a component |
| State | Data that changes and causes a redraw |
| Hook | A React function starting with `use…` (`useState`, `useEffect`, `useApp`) |
| Context | React's way to share data with all child components (`AppContext`) |
| Toast | The small pop-up error message in the corner |
| Endpoint | One HTTP URL the server answers, e.g. `GET /api/health` |
| WebSocket | A long-lived two-way connection |
| Heartbeat | The periodic `ping`/`pong` that keeps the connection alive |
| Session token | A random string that proves who you are after login |
| Broadcast | Sending a message to every member of a room |
| View | The part of the game state one player is allowed to see (`view_for`) |
| Phase | The current step of the game's state machine (`nomination`, `election`…) |
| Spectator | Someone in the room who isn't in the game; `game.me === null` |
| Host | The room owner; only the host can start or reset the game |
| Grace period | The 30 s a disconnected player has to come back before leaving the room |
| Seed | A number that makes the "random" shuffles repeatable, used in tests |
