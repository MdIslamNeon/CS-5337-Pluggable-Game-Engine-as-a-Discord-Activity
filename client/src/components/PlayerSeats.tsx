import { img, portrait, roleIcon } from '../assets';
import type { GamePlayer, GameView, RoomDetail } from '../types';

const ROLE_TEXT = { liberal: 'Liberal', fascist: 'Fascist', hitler: 'Hitler' } as const;

interface Props {
  game: GameView;
  room: RoomDetail;
  selectable: Set<string>;
  selected: string | null;
  onSelect: (id: string) => void;
}

export default function PlayerSeats({ game, room, selectable, selected, onSelect }: Props) {
  const online = new Map(room.members.map((m) => [m.id, m.online]));
  const showLastVotes = game.phase !== 'election' && game.lastElection;

  return (
    <ul className="seats">
      {game.players.map((p) => {
        const canPick = selectable.has(p.id);
        const classes = [
          'seat',
          p.alive ? '' : 'dead',
          canPick ? 'pickable' : '',
          selected === p.id ? 'selected' : '',
          p.id === game.me?.id ? 'me' : '',
          online.get(p.id) === false ? 'offline' : '',
        ].join(' ');
        const vote = showLastVotes ? game.lastElection!.votes[p.id] : undefined;
        return (
          <li key={p.id}>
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
              {game.phase === 'election' && p.alive && !p.hasVoted && (
                <img className="seat-vote" src={img.iconBusy} alt="Thinking" />
              )}
              {vote !== undefined && (
                <img className="seat-vote" src={vote ? img.iconJa : img.iconNein} alt={vote ? 'Ja' : 'Nein'} />
              )}
            </button>
          </li>
        );
      })}
    </ul>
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
