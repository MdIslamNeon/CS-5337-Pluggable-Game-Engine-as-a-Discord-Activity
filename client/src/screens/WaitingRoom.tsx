import { portrait } from '../assets';
import { useApp } from '../store';
import appIcon from '@assets/branding/secret-hitler-icon.png';

export default function WaitingRoom() {
  const { user, room, send } = useApp();
  if (!room) return null;
  const isHost = room.hostId === user.id;
  const emptySeats = Math.max(room.maxPlayers - room.members.length, 0);
  const botCount = room.members.filter((m) => m.is_bot).length;

  let hint: string;
  if (emptySeats > 0) {
    hint = `${emptySeats} empty seat${emptySeats > 1 ? 's' : ''} will be filled with bots when the game starts.`;
  } else if (botCount > 0) {
    hint = `Room is full (${botCount} bot${botCount > 1 ? 's' : ''}). New players who join take a bot's seat.`;
  } else {
    hint = 'Room is full — the host can start the game.';
  }

  return (
    <div className="page">
      <header className="topbar">
        <div className="brand">
          <img className="brand-icon" src={appIcon} alt="" />
          <div>
            <h1 className="brand-title">{room.name}</h1>
            <div className="brand-sub">Waiting Room</div>
          </div>
        </div>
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
              {m.is_bot && <span className="tag">Bot</span>}
              {!m.online && <span className="tag muted">Offline</span>}
              {isHost && m.is_bot && (
                <button className="link" onClick={() => send({ type: 'room.removeBot', data: { botId: m.id } })}>
                  Remove
                </button>
              )}
            </li>
          ))}
          {Array.from({ length: emptySeats }, (_, i) => (
            <li key={`empty-${i}`} className="member empty">
              <span>Empty seat</span>
              {isHost && i === 0 && (
                <button className="secondary" onClick={() => send({ type: 'room.addBot' })}>
                  + Add bot
                </button>
              )}
            </li>
          ))}
        </ul>
        <div className="row spread">
          <p className="muted">{hint}</p>
          {isHost ? (
            <button onClick={() => send({ type: 'room.start' })}>Start game</button>
          ) : (
            <span className="muted">Waiting for the host to start…</span>
          )}
        </div>
      </section>
    </div>
  );
}
