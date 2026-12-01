import { useState } from 'react';
import { portrait } from '../assets';
import { useApp } from '../store';

const STATUS_TEXT = { waiting: 'Waiting', playing: 'In game', finished: 'Finished' } as const;

export default function LobbyScreen() {
  const { user, rooms, send, logout } = useApp();
  const [name, setName] = useState('');
  const [maxPlayers, setMaxPlayers] = useState(10);
  const [code, setCode] = useState('');

  const create = (e: React.FormEvent) => {
    e.preventDefault();
    send({ type: 'lobby.create', data: { name, maxPlayers } });
  };
  const joinByCode = (e: React.FormEvent) => {
    e.preventDefault();
    if (code.trim()) send({ type: 'lobby.join', data: { roomId: code.trim().toUpperCase() } });
  };

  return (
    <div className="page">
      <header className="topbar">
        <h1>Secret Hitler · Lobby</h1>
        <div className="me-chip">
          <img src={portrait(user.avatar)} alt="" />
          <span>{user.name}</span>
          {user.is_dev && (
            <button className="link" onClick={logout}>
              Log out
            </button>
          )}
        </div>
      </header>

      <div className="lobby-grid">
        <section className="panel">
          <h2>Create a room</h2>
          <form className="stack" onSubmit={create}>
            <input placeholder={`${user.name}'s room`} maxLength={32} value={name} onChange={(e) => setName(e.target.value)} />
            <label className="row">
              Max players
              <select value={maxPlayers} onChange={(e) => setMaxPlayers(Number(e.target.value))}>
                {[5, 6, 7, 8, 9, 10].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit">Create</button>
          </form>

          <h2>Join with a room code</h2>
          <form className="row" onSubmit={joinByCode}>
            <input
              className="code-input"
              placeholder="Room code"
              maxLength={5}
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
            />
            <button type="submit" disabled={!code.trim()}>
              Join
            </button>
          </form>
        </section>

        <section className="panel">
          <div className="row spread">
            <h2>Rooms</h2>
            <button className="secondary" onClick={() => send({ type: 'lobby.list' })}>
              Refresh
            </button>
          </div>
          {rooms.length === 0 && <p className="muted">No rooms yet. Create one!</p>}
          <ul className="room-list">
            {rooms.map((r) => (
              <li key={r.id} className="room-item">
                <div>
                  <div className="room-name">{r.name}</div>
                  <div className="muted">
                    #{r.id} · {r.playerCount}/{r.maxPlayers} players · {STATUS_TEXT[r.status]}
                  </div>
                </div>
                <button
                  disabled={r.status === 'waiting' && r.playerCount - r.botCount >= r.maxPlayers}
                  onClick={() => send({ type: 'lobby.join', data: { roomId: r.id } })}
                >
                  {r.status === 'waiting' ? 'Join' : 'Watch'}
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
