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

type Side = 'top' | 'right' | 'bottom' | 'left';

/**
 * Split n players over the four sides of the table.
 * Seats run clockwise: top (L→R), right (T→B), bottom (R→L), left (B→T).
 */
function sideCounts(n: number): Record<Side, number> {
  const perSide = n >= 7 ? 2 : n >= 3 ? 1 : 0;
  const rest = n - perSide * 2;
  return { top: Math.ceil(rest / 2), right: perSide, bottom: Math.floor(rest / 2), left: perSide };
}

export default function PlayerSeats({ game, room, selectable, selected, onSelect, children, info }: Props) {
  const online = new Map(room.members.map((m) => [m.id, m.online]));
  const players = [...game.players].sort((a, b) => a.seat - b.seat);
  const n = players.length;
  const counts = sideCounts(n);

  // Rotate so that the local player sits at the bottom centre.
  const meIdx = players.findIndex((p) => p.id === game.me?.id);
  const bottomCentre = counts.top + counts.right + Math.floor(counts.bottom / 2);
  const shift = meIdx >= 0 ? meIdx - bottomCentre : 0;
  const ordered = players.map((_, k) => players[(((k + shift) % n) + n) % n]);

  let cursor = 0;
  const take = (count: number) => ordered.slice(cursor, (cursor += count));
  const sides: Record<Side, GamePlayer[]> = {
    top: take(counts.top),
    right: take(counts.right),
    bottom: take(counts.bottom).reverse(), // clockwise → displayed left to right
    left: take(counts.left).reverse(),
  };

  const myBottomIdx = sides.bottom.findIndex((p) => p.id === game.me?.id);
  const infoOrder = myBottomIdx >= 0 ? myBottomIdx * 2 + 1 : sides.bottom.length * 2;

  const renderSeat = (p: GamePlayer, i: number) => (
    <Seat
      key={p.id}
      order={i * 2}
      game={game}
      p={p}
      canPick={selectable.has(p.id)}
      selected={selected === p.id}
      offline={online.get(p.id) === false}
      onSelect={onSelect}
    />
  );

  return (
    <div className="table">
      {(Object.keys(sides) as Side[]).map((side) => (
        <ul key={side} className={`table-side table-${side}`}>
          {sides[side].map(renderSeat)}
          {side === 'bottom' && info && (
            // Right after my seat; at the end of the row when spectating.
            <li className="table-info" style={{ order: infoOrder }}>
              {info}
            </li>
          )}
        </ul>
      ))}
      <div className="table-center">{children}</div>
    </div>
  );
}

interface SeatProps {
  order: number;
  game: GameView;
  p: GamePlayer;
  canPick: boolean;
  selected: boolean;
  offline: boolean;
  onSelect: (id: string) => void;
}

function Seat({ order, game, p, canPick, selected, offline, onSelect }: SeatProps) {
  const showLastVotes = game.phase !== 'election' && game.lastElection;
  const vote = showLastVotes ? game.lastElection!.votes[p.id] : undefined;
  const classes = [
    'seat',
    p.alive ? '' : 'dead',
    canPick ? 'pickable' : '',
    selected ? 'selected' : '',
    p.id === game.me?.id ? 'me' : '',
    offline ? 'offline' : '',
  ].join(' ');

  return (
    <li style={{ order }}>
      <button className={classes} disabled={!canPick} onClick={() => onSelect(p.id)}>
        <div className="seat-portrait">
          <img src={portrait(p.avatar)} alt="" />
          {p.role && <img className="seat-role" src={roleIcon[p.role]} alt={ROLE_TEXT[p.role]} title={ROLE_TEXT[p.role]} />}
          {!p.alive && <div className="seat-dead">✕</div>}
        </div>
        <div className="seat-name">
          {p.seat + 1}. {p.name}
        </div>
        <div className="seat-tags">
          <SeatTags game={game} p={p} />
        </div>
        {game.phase === 'election' && p.alive && !p.hasVoted && <img className="seat-vote" src={img.iconBusy} alt="Thinking" />}
        {vote !== undefined && <img className="seat-vote" src={vote ? img.iconJa : img.iconNein} alt={vote ? 'Ja' : 'Nein'} />}
      </button>
    </li>
  );
}

function SeatTags({ game, p }: { game: GameView; p: GamePlayer }) {
  const tags: string[] = [];
  if (p.id === game.presidentId) tags.push('President');
  if (p.id === game.chancellorId) tags.push('Chancellor');
  if (p.id === game.nomineeId) tags.push('Chancellor nominee');
  if (game.phase === 'nomination' && p.alive && p.id !== game.presidentId && !game.eligibleChancellorIds.includes(p.id))
    tags.push('Term-limited');
  if (game.phase === 'election' && p.alive) tags.push(p.hasVoted ? 'Voted' : 'Voting');
  return (
    <>
      {tags.map((t) => (
        <span key={t} className={`tag ${t === 'President' ? 'tag-president' : t.startsWith('Chancellor') ? 'tag-chancellor' : ''}`}>
          {t}
        </span>
      ))}
    </>
  );
}
