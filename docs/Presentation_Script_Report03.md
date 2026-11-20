# Presentation Script — Project Report 03 (Group 03)

Speech script for `Project Report_03_Group03.pptx`.
Each chapter is about 450–600 words, which is 3–5 minutes at a normal speaking pace (~130 words per minute).
`[Slide N]` marks when to move to the next slide.

---

## Opening (≈ 30 seconds)

**[Slide 1 — Title]**

Good afternoon, everyone. We are Group 03, and our project is *Competitive Board Game as a Discord Activity*. Our team is Md Islam, our project lead; Zhiqiang Bao, our architecture lead; Abulaiti Aliya, our UI lead; and Lisa Liu, our documentation lead.

**[Slide 2 — Table of Contents]**

Today's talk has five parts. First, a short recap of the project. Then we walk through the system architecture, the frontend, and the backend. We finish with our progress, our testing results, our next steps, and what each team member contributed.

---

## Chapter 01 — Project Overview (≈ 3 minutes)

**[Slide 3 — Section: Project Overview]**

Let's start with a quick reminder of what we are building and why.

Discord is where a lot of people already spend time together. Friends sit in a voice channel and talk, often for hours. Discord Activities let a developer run a web app inside that voice channel, so everyone in the call can open the same app without leaving Discord. That makes Activities a great fit for party games: the voice chat is already there, and the game only has to handle the table.

**[Slide 4 — Quick Recap]**

The game we picked is a social deduction board game for five to ten players, Secret Hitler.

At the start, every player is secretly given a role. Most players are Liberals. The rest are Fascists, and one of the Fascists is secretly Hitler. The Liberals don't know who anyone is. The Fascists know each other. In small games, Hitler also knows who the Fascists are.

Each round, the players elect a government made of a President and a Chancellor. That government draws policy cards and passes one of them. The cards are either Liberal or Fascist. The Liberals want to pass Liberal policies and find Hitler. The Fascists want to pass Fascist policies, hide who they are, and get Hitler elected as Chancellor late in the game.

Because nobody can see what cards the government actually drew, the whole game is about talking, accusing, and bluffing. That is why the game fits a voice channel so well. Discord handles the conversation. Our app handles the hidden information and the rules.

There is a second goal hidden in our project title: a *pluggable game engine*. We did not want to build one game that is tied to everything around it. We wanted the login, the lobby, and the networking to be shared parts, with the game rules as one module that plugs in. Secret Hitler is the first game on that engine. Later, a second game should be able to plug in without changing the lobby or the networking. We will come back to this when we talk about GameCore.

So to sum up: the product is a full Secret Hitler game that runs inside a Discord voice channel, and the design goal is an engine where games are interchangeable.

With that context, let's look at how the system is put together.

---

## Chapter 02 — System Architecture (≈ 4–5 minutes)

**[Slide 5 — Section: Architecture]**

**[Slide 6 — System Architecture]**

This diagram shows the whole system.

On the left are the two ways a player can reach us. The main one is the Discord client. When someone starts our Activity in a voice channel, Discord loads our React and TypeScript app inside an iframe. The second way is a regular browser. That is our development mode. It talks to exactly the same API endpoints, which lets us test with several browser tabs without opening Discord every time.

In the middle is our server. It is a single Python process built on FastAPI and Uvicorn. Inside that process we have four modules with clear jobs.

- **Gateway** is the front door. It routes HTTP requests and runs the WebSocket hub. It also sends every player their own version of the game state, and it gives players a grace period to reconnect.
- **Login** handles Discord OAuth2, issues our own session tokens, and provides the developer login.
- **Lobby** manages rooms. It creates five-character room codes, tracks who the host is and who sits in which seat, and handles starting and restarting a game.
- **GameCore** holds the game rules behind a common `GameEngine` interface. Today that means the Secret Hitler rules, plus the logic that builds a view for each player.

On the right is the Discord API. We only use it to confirm who the user is.

The tech stack is at the bottom: React 18 with TypeScript and Vite 6 on the frontend, plus the Discord Embedded App SDK; Python 3.9 or later with FastAPI on the backend; JSON over WebSocket for real-time messages; and pytest for testing.

**[Slide 7 — Login & Connection Flow]**

This slide shows what happens when a player opens the Activity.

In steps one and two, the client calls `ready()` and then `authorize()` on the Discord SDK, and Discord gives back a one-time OAuth code. In step three, the client sends that code to our server at `POST /api/auth/discord`. In steps four and five, the server exchanges the code for an access token and calls Discord's `/users/@me` to find out who the user is. In step six, we return our own session token, the Discord access token, and the user's profile. In step seven, the client calls `authenticate()` on the SDK with the access token, which completes the Discord side. In step eight, the client opens one WebSocket connection with the session token, and the server answers with a `session` message.

The Discord client secret never leaves our server. The browser only ever sees the one-time code and tokens.

In browser dev mode, a single call to `POST /api/auth/dev` with a nickname replaces steps one to seven. It only works when `ALLOW_DEV_LOGIN` is set to true, and it is off by default.

**[Slide 8 — Communication Protocol]**

Finally, the protocol. We use HTTP, under the `/api` prefix, for things that happen once: a health check, public config, the two login endpoints, getting the current user, listing the game types we have, and listing the rooms in a channel.

Everything in real time goes over the WebSocket. Every message has the same shape: a `type` and a `data` object. The client sends lobby messages like `lobby.create` and `lobby.join`, room messages like `room.start` and `room.reset`, and in-game moves as `game.action` with an action name and a payload. The game actions are listed at the bottom: nominate, vote, discard, propose veto, respond to a veto, use a power, and end a peek.

The server mostly answers with `room.state`. The key design point is printed at the bottom of the slide: **`room.state` is built separately for each player.** Hidden roles and the cards in someone's hand never leave the server unless that player is allowed to see them. You can't cheat by opening the browser developer tools, because the secret data simply isn't there.

---

## Chapter 03 — Frontend (≈ 3–4 minutes)

**[Slide 9 — Section: Frontend]**

**[Slide 10 — Title Card]**

Now let's look at what players actually see. This is our title card, which uses the cover art we adapted for the project. It is the first thing players see when they launch the Activity.

**[Slide 11 — Frontend Architecture]**

The client has four screens, shown across the top.

The **Login** screen signs players in automatically through the Discord SDK. In dev mode it asks for a nickname instead. The **Lobby** lets you create a room or join one with a code, and it lists the rooms that already exist in your voice channel. The **Waiting Room** shows the seats, and the host can start the game once five to ten players have joined. The **Game** screen holds the boards, the player seats, the action panel, and the game log. When a game ends, the host can take everyone back to the room to play again.

Under the screens there are three layers.

First, `App.tsx` and `store.ts`. We don't use a router. The screen is chosen from the current state: if you're not logged in, you see Login; if you're in a room that's playing, you see the Game. A single `AppContext` holds the user, the room list, the current room, and your game view. Any error the server sends is shown as a toast message.

Second, the `net` folder. `auth.ts` runs the Discord authorize-and-authenticate steps we just covered. `socket.ts` manages one WebSocket for the whole app, with automatic reconnect and a heartbeat. Sessions are stored per browser tab, so each tab is a separate player. That is what makes it possible to test a seven-player game on one laptop.

Third, the `components` folder. `Boards` draws the policy tracks, the election tracker, and the draw and discard piles. `PlayerSeats` shows each player's votes and badges, and any roles you are allowed to know. `ActionPanel` changes based on the current phase of the game, so you only see the buttons you can use right now.

**[Slide 12 — Login, Lobby & Waiting Room]**

Here are the first three screens. On the left is the dev-mode login. Inside Discord this step is automatic. In the middle is the lobby, where you create a room or type a five-character code. On the right is the waiting room, where the host presses Start once five to ten players are seated.

**[Slide 13 — Game Screen]**

This is the main game screen. The **boards** show the Liberal and Fascist tracks, the election tracker, and the draw and discard piles. The **seats** show who is President and who is Chancellor, how everyone voted, and any roles you are allowed to see. For example, a Fascist sees their teammates highlighted. The **action panel** is where you nominate, vote *Ja!* or *Nein*, discard a policy, request a veto, or use a presidential power. The **sidebar** has your secret role envelope and a live game log, so players can check what happened earlier while they argue. When the game ends, a banner shows the winning team and every role is revealed.

---

## Chapter 04 — Backend (≈ 4–5 minutes)

**[Slide 14 — Section: Backend]**

**[Slide 15 — Gateway & Login]**

Now let's look at the server, one module at a time.

The **Gateway** lives in `server/app/gateway`. `http.py` contains the REST endpoints we listed earlier. `ws.py` is the WebSocket hub. Inside it is a dispatch table that maps each message type to a handler function, so adding a new message type means adding one entry.

There are three rules the gateway always follows. First, after any change, every member of the room gets a fresh `room.state` built for that player. Second, an illegal move is sent back as an error to the player who made it and to no one else. Third, disconnects are handled gently. If someone's connection drops, their seat is held for thirty seconds. If a game is already running, they keep their seat until they reconnect, so a short Wi-Fi drop doesn't ruin the game.

The **Login** module lives in `server/app/login`. It runs the Discord OAuth2 exchange: code to access token, then `/users/@me`, using async `httpx` so a slow call to Discord doesn't block other players. It then issues a random session token that lasts twenty-four hours. That token is sent as a Bearer header on HTTP requests, or as a `token` query parameter on the WebSocket. There is no registration: any Discord user can play. The dev login is there for local testing with several tabs, and it is off by default.

**[Slide 16 — Lobby & Room Lifecycle]**

The **Lobby** controls the room lifecycle. Creating a room gives you a five-character code, and the creator becomes the host. The room starts out **WAITING**, while people join and leave using the code. When the host starts with at least five players, it moves to **PLAYING**. When a win condition is reached, it moves to **FINISHED**. From there the host can send everyone back to the room and play again.

A few details we're proud of. Room codes leave out characters that look alike, like the letter O and zero, or I and one, so people can read them out loud over voice chat. Rooms belong to a Discord voice channel, so you only see the games in your own call. Seat order is join order. If the host leaves, the next member becomes host, and an empty room is deleted. Each player can be in only one room at a time. Most importantly for our engine, the lobby talks to games through only two calls: `create_game()` and `handle_action()`.

**[Slide 17 — GameCore: a Pluggable Engine]**

That leads to the core idea of the project. `GameEngine` is an abstract class. Every game declares its type and its minimum and maximum number of players. It implements `handle_action` for a player, an action, and a payload. It implements `view_for(player)`, which returns only what that player is allowed to see. It has an `is_over` flag. When a move is illegal, it raises a `GameError` with a message.

`SecretHitlerGame` is our first implementation, for five to ten players. It is registered in `GAME_REGISTRY`. Adding another game takes three steps: subclass `GameEngine`, register the class, and add a screen for it on the frontend. The lobby and the gateway don't need to change at all. We also use a seeded random number generator, so shuffles and role deals can be repeated exactly in tests.

**[Slide 18 — Game Flow: One Round]**

Finally, here is what the engine runs for each round. The President nominates a Chancellor. Everyone votes *Ja!* or *Nein*. If the vote passes, the President draws three policies and discards one, and the Chancellor discards one of the remaining two and enacts the last. If that Fascist slot on the board has a power, the President uses it, and then the presidency moves clockwise.

The engine also handles the edge cases: the election tracker, the veto after five Fascist policies, term limits, and powers that change with the number of players, as shown in the table. Liberals win with five Liberal policies or by executing Hitler. Fascists win with six Fascist policies, or by electing Hitler as Chancellor after three Fascist policies.

---

## Chapter 05 — Progress & Team (≈ 3–4 minutes)

**[Slide 19 — Section: Progress & Team]**

To finish, let's go over what we've completed, how we tested it, what comes next, and who did what.

**[Slide 20 — Completed Work & Testing]**

Since the last report, the project has gone from a title card and a lobby mock-up to a full, playable game.

On planning, we have our planning document, and our rules now follow the official game. The title card and lobby from last time are now part of a four-screen React client. The backend is complete in Python and FastAPI, with all four modules: gateway, login, lobby, and game core. The game itself is the full version of Secret Hitler: five to ten players, all three board layouts, every presidential power, the veto, term limits, the election tracker, and reshuffling the deck when it runs low. For development, we wrote a bot script that fills a room with players who make random legal moves, so one person can test a full game alone. And we have documentation: a README and a full system guide in both English and Chinese.

Here are the numbers on the right. We have **27 automated tests** passing in pytest, covering the rules engine and the gateway. We ran a **full seven-player game from start to finish** in headless Chrome, with one real client and six bots. In total the project has about **3,300 lines** of Python and TypeScript.

**[Slide 21 — Next Steps]**

Before the next report, we have four goals. First, deploy behind HTTPS and test inside a real Discord voice channel. So far most of our testing has been in browser dev mode. Second, translate the interface into English, since the text is currently in Chinese. Third, playtest with the whole team and fix the rough edges we find. Fourth, set up continuous integration, so the tests and the build run on every pull request.

Later on, we'd like to store rooms and sessions outside of memory, for example in Redis, so that restarting the server doesn't end games in progress. We'd like a portrait layout for Discord mobile, plus animations and sound for votes and policies. And to really prove the engine idea, we want to plug in a second, smaller game using the same interface.

**[Slide 22 — Team Contribution]**

Finally, the team. Md Islam set up Discord sign-in, made the cover and icon art with proper license credits, and worked on splitting the backend into modules. Abulaiti Aliya built the lobby structure and worked with the backend side on how the lobby connects to the server. Lisa Liu wrote the planning document, made the title card, and refined the lobby structure. Zhiqiang Bao, as architecture lead, *[fill in — the slide's box is currently empty]*.

**[Slide 23 — Thanks]**

That's our project. Thank you for listening. We're happy to take any questions.

---

### Notes for the presenters

- Slide 1 still says **"Project Report 02"**. It should probably be changed to 03.
- Slide 22 has **no contribution text for Zhiqiang Bao**. Fill it in on the slide and in the script above.
- If you split the talk by speaker, a natural split is: Overview → Md Islam, Architecture & Backend → Zhiqiang Bao, Frontend → Abulaiti Aliya, Progress & Team → Lisa Liu. Adjust as you like.
