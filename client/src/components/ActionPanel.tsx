import { useState, type ReactNode } from 'react';
import { img, policyCard, victory } from '../assets';
import { useApp } from '../store';
import type { GameView, Policy } from '../types';
import { POWER_TEXT } from './Boards';
import './ActionPanel.css';

const ROLE_TEXT = { liberal: 'Liberal', fascist: 'Fascist', hitler: 'Hitler' } as const;

interface Props {
  game: GameView;
  selected: string | null;
  clearSelected: () => void;
}

/**
 * Everything the local player has to do is rendered on top of the boards in the
 * middle of the table. When it is someone else's turn only a small status pill
 * is shown; once you act the phase changes and the overlay disappears.
 */
export default function ActionPanel({ game, selected, clearSelected }: Props) {
  const { act } = useApp();
  const me = game.me;
  const name = (id: string | null) => game.players.find((p) => p.id === id)?.name ?? '?';
  const president = name(game.presidentId);
  const isPresident = me?.id === game.presidentId;
  const isChancellor = me?.id === game.chancellorId;

  const confirm = (action: string) => {
    if (!selected) return;
    act(action, { targetId: selected });
    clearSelected();
  };

  if (game.phase === 'game_over') return <GameOver game={game} />;
  if (!me) return <Status>Spectating: you can only see public information.</Status>;
  if (!me.alive) return <Status>You have been executed and can no longer act.</Status>;

  switch (game.phase) {
    case 'nomination':
      if (!isPresident) return <Status>Waiting for President {president} to nominate a Chancellor…</Status>;
      return (
        <Overlay compact president title="Nominate a Chancellor">
          <TrackerWarning game={game} />
          <Hint>Click a highlighted player to nominate them. Everyone then votes on your pick.</Hint>
          {selected && <button onClick={() => confirm('nominate')}>Nominate {name(selected)}</button>}
        </Overlay>
      );

    case 'election':
      return <Vote game={game} president={president} nominee={name(game.nomineeId)} />;

    case 'president_discard':
      if (!isPresident) return <Status>President {president} is looking at 3 policies…</Status>;
      return (
        <Overlay president title="Discard one policy">
          <Hint>Discard in secret. The other two go to Chancellor {name(game.chancellorId)}.</Hint>
          <Hand cards={me.hand} onPick={(index) => act('discard', { index })} />
        </Overlay>
      );

    case 'chancellor_discard':
      if (!isChancellor) return <Status>Chancellor {name(game.chancellorId)} is choosing a policy…</Status>;
      return (
        <Overlay title="Chancellor: discard one policy">
          <Hint>Discard in secret. The other one is enacted.</Hint>
          <Hand cards={me.hand} onPick={(index) => act('discard', { index })} />
          {game.vetoUnlocked && !game.vetoRejected && (
            <button className="secondary" onClick={() => act('propose_veto')}>
              Propose a veto
            </button>
          )}
          {game.vetoRejected && <p className="muted">The President rejected the veto. You must enact a policy.</p>}
        </Overlay>
      );

    case 'veto_response':
      if (!isPresident) return <Status>The Chancellor proposed a veto. Waiting for President {president}…</Status>;
      return (
        <Overlay president title="The Chancellor proposes a veto">
          <Hint>Accept to discard both policies. The election tracker moves up by 1.</Hint>
          <div className="row center">
            <button onClick={() => act('veto_response', { accept: true })}>Accept veto</button>
            <button className="secondary" onClick={() => act('veto_response', { accept: false })}>
              Reject
            </button>
          </div>
        </Overlay>
      );

    case 'executive_action': {
      const power = game.pendingPower!;
      if (!isPresident) return <Status>President {president} is using: {POWER_TEXT[power]}…</Status>;
      if (power === 'peek') {
        return (
          <Overlay president title="Peek at the top 3 policies">
            <Hint>Next 3 policies, left to right. Only you see them, and you may lie.</Hint>
            <Hand cards={me.peek} />
            <button onClick={() => act('end_peek')}>Done</button>
          </Overlay>
        );
      }
      const hint = {
        investigate: 'Click a player to secretly see their party. You may lie about it.',
        special_election: 'Click a player to be the next President candidate.',
        execute: 'Click a player to execute. If they are Hitler, the Liberals win.',
      }[power];
      return (
        <Overlay compact president title={POWER_TEXT[power]}>
          <Hint>{hint}</Hint>
          {selected && (
            <button className={power === 'execute' ? 'danger' : ''} onClick={() => confirm('use_power')}>
              {POWER_TEXT[power]}: {name(selected)}
            </button>
          )}
        </Overlay>
      );
    }

    default:
      return null;
  }
}

/** Full overlay covers the boards; compact sits at the top so the table stays visible. */
function Overlay({
  title,
  compact,
  president,
  children,
}: {
  title: string;
  compact?: boolean;
  president?: boolean;
  children: ReactNode;
}) {
  return (
    <div className={`table-overlay ${compact ? 'compact' : ''}`}>
      <div className="overlay-body">
        {president && <p className="president-banner">You Are The President</p>}
        <h2>{title}</h2>
        {children}
      </div>
    </div>
  );
}

function Hint({ children }: { children: ReactNode }) {
  return <p className="game-hint">Hint: {children}</p>;
}

function TrackerWarning({ game }: { game: GameView }) {
  if (game.electionTracker !== 2) return null;
  return <p className="tracker-warning">One more failed government enacts the top policy!</p>;
}

function Status({ children }: { children: ReactNode }) {
  return <div className="table-status">{children}</div>;
}

function Vote({ game, president, nominee }: { game: GameView; president: string; nominee: string }) {
  const { act } = useApp();
  const me = game.me!;
  const [reopen, setReopen] = useState(false);

  if (me.myVote !== null && !reopen) {
    return (
      <Status>
        You voted <b>{me.myVote ? 'Ja' : 'Nein'}</b>. Waiting for the others…
        <button className="link" onClick={() => setReopen(true)}>
          Change
        </button>
      </Status>
    );
  }
  return (
    <Overlay title="Vote">
      <TrackerWarning game={game} />
      {game.nomineeId === me.id && <Hint>You’re the nominee. Win them over, then vote.</Hint>}
      <p>
        President <b>{president}</b> + Chancellor <b>{nominee}</b>?
      </p>
      <div className="vote-cards">
        {[true, false].map((ja) => (
          <button
            key={String(ja)}
            className={`vote-card ${me.myVote === ja ? 'chosen' : ''}`}
            onClick={() => {
              act('vote', { ja });
              setReopen(false);
            }}
          >
            <img src={ja ? img.voteYes : img.voteNo} alt={ja ? 'Ja!' : 'Nein'} />
          </button>
        ))}
      </div>
    </Overlay>
  );
}

function GameOver({ game }: { game: GameView }) {
  const { room, user, send } = useApp();
  const isHost = room?.hostId === user.id;
  const art = victory[game.winner ?? 'liberal'];
  return (
    <div className={`table-overlay game-over ${game.winner}`}>
      <div className="overlay-body">
        <img className="victory-art" src={art.header} alt={game.winner === 'liberal' ? 'Liberals win' : 'Fascists win'} />
        <p className="win-reason">{game.winReason}</p>
        <ul className="reveal">
          {game.players.map((p) => (
            <li key={p.id} className={p.role === 'liberal' ? 'lib' : 'fas'}>
              {p.name}: {ROLE_TEXT[p.role!]}
            </li>
          ))}
        </ul>
        {isHost ? (
          <button onClick={() => send({ type: 'room.reset' })}>Back to room, play again</button>
        ) : (
          <p className="muted">Waiting for the host to return to the room…</p>
        )}
      </div>
    </div>
  );
}

function Hand({ cards, onPick }: { cards: Policy[]; onPick?: (i: number) => void }) {
  return (
    <div className="hand">
      {cards.map((c, i) =>
        onPick ? (
          <button key={i} className="policy-card" onClick={() => onPick(i)} title="Discard this one">
            <img src={policyCard[c]} alt={c === 'liberal' ? 'Liberal policy' : 'Fascist policy'} />
          </button>
        ) : (
          <div key={i} className="policy-card">
            <img src={policyCard[c]} alt={c === 'liberal' ? 'Liberal policy' : 'Fascist policy'} />
          </div>
        ),
      )}
    </div>
  );
}
