import { useEffect, useMemo, useRef, useState } from 'react';
import { img, partyCard, roleCard, victory } from '../assets';
import ActionPanel from '../components/ActionPanel';
import Boards from '../components/Boards';
import PlayerSeats from '../components/PlayerSeats';
import { useApp } from '../store';
import type { GameView } from '../types';

const ROLE_TEXT = { liberal: 'Liberal', fascist: 'Fascist', hitler: 'Hitler' } as const;

function selectableIds(game: GameView): Set<string> {
  const me = game.me;
  if (!me || !me.alive || me.id !== game.presidentId) return new Set();
  if (game.phase === 'nomination') return new Set(game.eligibleChancellorIds);
  if (game.phase === 'executive_action' && game.pendingPower && game.pendingPower !== 'peek') {
    return new Set(
      game.players
        .filter((p) => p.alive && p.id !== me.id)
        .filter((p) => game.pendingPower !== 'investigate' || !game.investigatedIds.includes(p.id))
        .map((p) => p.id),
    );
  }
  return new Set();
}

export default function GameScreen() {
  const { room, game, send, user } = useApp();
  const [selected, setSelected] = useState<string | null>(null);
  const [showRole, setShowRole] = useState(false);

  useEffect(() => setSelected(null), [game?.phase, game?.presidentId, game?.pendingPower]);
  const selectable = useMemo(() => (game ? selectableIds(game) : new Set<string>()), [game]);

  if (!room || !game) return null;
  const me = game.me;
  const isHost = room.hostId === user.id;

  return (
    <div className="page game">
      <header className="topbar">
        <h1>
          {room.name} <span className="muted">#{room.id}</span>
        </h1>
        <div className="row">
          {me && (
            <button className="secondary" onClick={() => setShowRole((v) => !v)}>
              {showRole ? 'Hide role' : 'Show role'}
            </button>
          )}
          <button className="secondary" onClick={() => send({ type: 'lobby.leave' })}>
            Leave
          </button>
        </div>
      </header>

      <div className="game-grid">
        <div className="game-main">
          <Boards game={game} />
          <PlayerSeats game={game} room={room} selectable={selectable} selected={selected} onSelect={setSelected} />
          {game.phase === 'game_over' ? (
            <GameOver game={game} isHost={isHost} onReset={() => send({ type: 'room.reset' })} />
          ) : (
            <ActionPanel game={game} selected={selected} clearSelected={() => setSelected(null)} />
          )}
        </div>

        <aside className="game-side">
          {me && (
            <section className="panel identity">
              <h2>My role</h2>
              <div className="role-wrap" onClick={() => setShowRole((v) => !v)}>
                <img
                  src={showRole ? roleCard(me.role, game.players.find((p) => p.id === me.id)!.seat) : img.roleEnvelope}
                  alt={showRole ? ROLE_TEXT[me.role] : 'Role envelope (click to reveal)'}
                />
              </div>
              {showRole && <KnownTeam game={game} />}
            </section>
          )}
          {me && me.investigations.length > 0 && (
            <section className="panel">
              <h2>Investigation results (only you can see)</h2>
              <ul className="investigations">
                {me.investigations.map((r) => (
                  <li key={r.targetId}>
                    <img src={partyCard[r.party]} alt="" />
                    <span>
                      {game.players.find((p) => p.id === r.targetId)?.name}: {r.party === 'liberal' ? 'Liberal' : 'Fascist'}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <GameLog game={game} />
        </aside>
      </div>
    </div>
  );
}

function KnownTeam({ game }: { game: GameView }) {
  const me = game.me!;
  const team = game.players.filter((p) => p.id !== me.id && p.role);
  if (me.role === 'liberal') return <p className="muted">You are a Liberal. You don't know anyone's role.</p>;
  if (team.length === 0) return <p className="muted">You are Hitler. You don't know who your teammates are.</p>;
  return (
    <ul className="known">
      {team.map((p) => (
        <li key={p.id}>
          {p.name}：<b className={p.role === 'liberal' ? 'lib' : 'fas'}>{ROLE_TEXT[p.role!]}</b>
        </li>
      ))}
    </ul>
  );
}

function GameOver({ game, isHost, onReset }: { game: GameView; isHost: boolean; onReset: () => void }) {
  const art = victory[game.winner ?? 'liberal'];
  return (
    <section className={`panel game-over ${game.winner}`}>
      <img src={art.header} alt={game.winner === 'liberal' ? 'Liberals win' : 'Fascists win'} />
      <p className="win-reason">{game.winReason}</p>
      <ul className="reveal">
        {game.players.map((p) => (
          <li key={p.id} className={p.role === 'liberal' ? 'lib' : 'fas'}>
            {p.name}：{ROLE_TEXT[p.role!]}
          </li>
        ))}
      </ul>
      <img src={art.footer} alt="" />
      {isHost ? <button onClick={onReset}>Back to room, play again</button> : <p className="muted">Waiting for the host to return to the room…</p>}
    </section>
  );
}

function GameLog({ game }: { game: GameView }) {
  const ref = useRef<HTMLOListElement>(null);
  useEffect(() => {
    ref.current?.scrollTo({ top: ref.current.scrollHeight });
  }, [game.log.length]);
  return (
    <section className="panel log">
      <h2>Game log</h2>
      <ol ref={ref}>
        {game.log.map((e) => (
          <li key={e.id} className={`log-${e.type}`}>
            {e.text}
          </li>
        ))}
      </ol>
    </section>
  );
}
