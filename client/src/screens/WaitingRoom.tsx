import { portrait } from '../assets';
import { useApp } from '../store';

export default function WaitingRoom() {
  const { user, room, send } = useApp();
  if (!room) return null;
  const isHost = room.hostId === user.id;
  const enough = room.members.length >= room.minPlayers;

  return (
    <div className="page">
      <header className="topbar">
        <h1>{room.name}</h1>
        <div className="row">
          <span className="room-code" title="Share this code with your friends">
            Room code <b>{room.id}</b>
          </span>
          <button className="secondary" onClick={() => send({ type: 'lobby.leave' })}>
            Leave room
          </button>
        </div>
      </header>

      <section className="panel">
        <h2>
          Players {room.members.length}/{room.maxPlayers}
        </h2>
        <ul className="member-grid">
          {room.members.map((m) => (
            <li key={m.id} className={`member ${m.online ? '' : 'offline'}`}>
              <img src={portrait(m.avatar)} alt="" />
              <span>{m.name}</span>
              {m.isHost && <span className="tag">Host</span>}
              {!m.online && <span className="tag muted">Offline</span>}
            </li>
          ))}
        </ul>
        <div className="row spread">
          <p className="muted">
            {enough ? 'Enough players — the host can start the game.' : `At least ${room.minPlayers} players are needed to start (5–10 players).`}
          </p>
          {isHost ? (
            <button disabled={!enough} onClick={() => send({ type: 'room.start' })}>
              Start game
            </button>
          ) : (
            <span className="muted">Waiting for the host to start…</span>
          )}
        </div>
      </section>
    </div>
  );
}
