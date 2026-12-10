import { useState } from 'react';
import { portrait } from '../assets';
import { useApp } from '../store';
import appIcon from '@assets/branding/secret-hitler-icon.png';
import type { RoomSummary } from '../types';

const STATUS_TEXT = { waiting: 'Waiting', playing: 'In game', finished: 'Finished' } as const;

function isFull(r: RoomSummary) {
  return r.status === 'waiting' && r.playerCount - r.botCount >= r.maxPlayers;
}

const ROLE_TABLE: Record<number, { liberals: number; fascists: number }> = {
  5: { liberals: 3, fascists: 1 },
  6: { liberals: 4, fascists: 1 },
  7: { liberals: 4, fascists: 2 },
  8: { liberals: 5, fascists: 2 },
  9: { liberals: 5, fascists: 3 },
  10: { liberals: 6, fascists: 3 },
};

export default function LobbyScreen() {
  const { user, rooms, send, logout } = useApp();
  const [name, setName] = useState('');
  const [maxPlayers, setMaxPlayers] = useState(10);
  const [code, setCode] = useState('');

  const roles = ROLE_TABLE[maxPlayers];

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
        <div className="brand">
          <img className="brand-icon" src={appIcon} alt="" />
          <div>
            <h1 className="brand-title">Secret Hitler</h1>
            <div className="brand-sub">Game Lobby</div>
          </div>
        </div>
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
            <p className="role-hint">
              <span className="lib">{roles.liberals} Liberals</span>,{' '}
              <span className="fas">{roles.fascists} Fascists</span>,{' '}
              <span className="fas">1 Hitler</span>
            </p>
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
                                    <div className="room-name">
                    {r.name}
                    {/* NEW: coloured status badge; the colour comes from the CSS class */}
                    <span className={`status-badge status-${isFull(r) ? 'full' : r.status}`}>
                      {isFull(r) ? 'Full' : STATUS_TEXT[r.status]}
                    </span>
                  </div>
                  <div className="room-meta">
                    <span>Room code: {r.id}</span>
                    <span>Players: {r.playerCount}/{r.maxPlayers}</span>
                  </div>
                </div>
                <button
                  disabled={isFull(r)}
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
