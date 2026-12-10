import type { ReactNode } from 'react';
import { img, portrait, roleIcon } from '../assets';
import type { GamePlayer, GameView, RoomDetail } from '../types';

const ROLE_TEXT = { liberal: 'Liberal', fascist: 'Fascist', hitler: 'Hitler' } as const;

interface Props {
  game: GameView;
  room: RoomDetail;
  selectable: Set<string>;
  selected: string | null;
  onSelect: (id: string) => void;
  /** Rendered in the middle of the table (the boards). */
  children: ReactNode;
  /** Shown in the bottom row, right of the local player's seat. */
  info?: ReactNode;
}

export default function PlayerSeats({ game, room, selectable, selected, onSelect, children, info }: Props) {
  const online = new Map(room.members.map((m) => [m.id, m.online]));
  const players = [...game.players].sort((a, b) => a.seat - b.seat);

  return (
    <div className="table table-barred">
      <ul className="table-bar">
        {players.map((p) => (
          <li key={p.id}>
            <Seat
              game={game}
              p={p}
              canPick={selectable.has(p.id)}
              selected={selected === p.id}
              offline={online.get(p.id) === false}
              onSelect={onSelect}
            />
            {p.id === game.presidentId && <span className="president-label">is President</span>}
          </li>
        ))}
        {info && <li className="bar-info">{info}</li>}
      </ul>
      <div className="table-center">{children}</div>
    </div>
  );
}

interface SeatProps {
  game: GameView;
  p: GamePlayer;
  canPick: boolean;
  selected: boolean;
  offline: boolean;
  onSelect: (id: string) => void;
}

function Seat({ game, p, canPick, selected, offline, onSelect }: SeatProps) {
  const showLastVotes = game.phase !== 'election' && game.lastElection;
  const vote = showLastVotes ? game.lastElection!.votes[p.id] : undefined;
  const classes = [
    'seat',
    p.alive ? '' : 'dead',
    canPick ? 'pickable' : '',
    selected ? 'selected' : '',
    p.id === game.me?.id ? 'me' : '',
    offline ? 'offline' : '',
    p.id === game.presidentId ? 'president' : '',
  ].join(' ');

  return (
    <>
      <button className={classes} disabled={!canPick} onClick={() => onSelect(p.id)}>
        <div className="seat-portrait">
          <img src={portrait(p.avatar)} alt="" />
          {p.role && <img className="seat-role" src={roleIcon[p.role]} alt={ROLE_TEXT[p.role]} title={ROLE_TEXT[p.role]} />}
          {!p.alive && <div className="seat-dead">✕</div>}
        </div>
        <div className="seat-info">
          <div className="seat-name">
            {p.seat + 1}. {p.name}
          </div>
          <div className="seat-tags">
            <SeatTags game={game} p={p} />
          </div>
        </div>
        {game.phase === 'election' && p.alive && !p.hasVoted && <img className="seat-vote" src={img.iconBusy} alt="Thinking" />}
        {vote !== undefined && <img className="seat-vote" src={vote ? img.iconJa : img.iconNein} alt={vote ? 'Ja' : 'Nein'} />}
      </button>
    </>
  );
}

function SeatTags({ game, p }: { game: GameView; p: GamePlayer }) {
  const tags: string[] = [];
  if (p.id === game.chancellorId) tags.push('Chancellor');
  if (p.id === game.nomineeId) tags.push('Chancellor nominee');
  if (game.phase === 'nomination' && p.alive && p.id !== game.presidentId && !game.eligibleChancellorIds.includes(p.id))
    tags.push('Term-limited');
  if (game.phase === 'election' && p.alive) tags.push(p.hasVoted ? 'Voted' : 'Voting');
  return (
    <>
      {tags.map((t) => (
        <span key={t} className={`tag ${t.startsWith('Chancellor') ? 'tag-chancellor' : ''}`}>
          {t}
        </span>
      ))}
    </>
  );
}
