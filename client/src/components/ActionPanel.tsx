import { img, policyCard } from '../assets';
import { useApp } from '../store';
import type { GameView, Policy } from '../types';
import { POWER_TEXT } from './Boards';

interface Props {
  game: GameView;
  selected: string | null;
  clearSelected: () => void;
}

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

  if (!me) return <Panel title="Spectating">You are spectating and can only see public information.</Panel>;
  if (!me.alive) return <Panel title="You have been executed">Executed players cannot vote, hold office, or reveal game information.</Panel>;

  switch (game.phase) {
    case 'nomination':
      if (!isPresident) return <Panel title="Nominate a Chancellor">Waiting for President {president} to nominate a Chancellor…</Panel>;
      return (
        <Panel title="You are the presidential candidate">
          <p>Click a highlighted player to nominate them as Chancellor.</p>
          {selected && (
            <button onClick={() => confirm('nominate')}>Nominate {name(selected)} as Chancellor</button>
          )}
        </Panel>
      );

    case 'election':
      return (
        <Panel title="Vote">
          <p>
            Do you support President <b>{president}</b> and Chancellor <b>{name(game.nomineeId)}</b> forming a government?
          </p>
          <div className="vote-cards">
            {[true, false].map((ja) => (
              <button
                key={String(ja)}
                className={`vote-card ${me.myVote === ja ? 'chosen' : ''}`}
                onClick={() => act('vote', { ja })}
              >
                <img src={ja ? img.voteYes : img.voteNo} alt={ja ? 'Ja!' : 'Nein'} />
              </button>
            ))}
          </div>
          <p className="muted">
            {me.myVote === null ? 'Please vote.' : `You voted ${me.myVote ? 'Ja' : 'Nein'}. You can change your vote until everyone has voted.`}
          </p>
        </Panel>
      );

    case 'president_discard':
      if (!isPresident) return <Panel title="Legislative session">President {president} is looking at 3 policies…</Panel>;
      return (
        <Panel title="President: discard one policy">
          <p>Click the policy to discard. The other two go to Chancellor {name(game.chancellorId)}.</p>
          <Hand cards={me.hand} onPick={(index) => act('discard', { index })} />
        </Panel>
      );

    case 'chancellor_discard':
      if (!isChancellor) return <Panel title="Legislative session">Chancellor {name(game.chancellorId)} is choosing a policy…</Panel>;
      return (
        <Panel title="Chancellor: discard one policy">
          <p>Click the policy to discard. The other one will be enacted.</p>
          <Hand cards={me.hand} onPick={(index) => act('discard', { index })} />
          {game.vetoUnlocked && !game.vetoRejected && (
            <button className="secondary" onClick={() => act('propose_veto')}>
              Propose a veto
            </button>
          )}
          {game.vetoRejected && <p className="muted">The President rejected the veto. You must enact a policy.</p>}
        </Panel>
      );

    case 'veto_response':
      if (!isPresident) return <Panel title="Veto">The Chancellor proposed a veto. Waiting for President {president} to decide…</Panel>;
      return (
        <Panel title="The Chancellor proposes a veto">
          <p>If you agree, both policies are discarded and the election tracker moves up by 1.</p>
          <div className="row">
            <button onClick={() => act('veto_response', { accept: true })}>Accept veto</button>
            <button className="secondary" onClick={() => act('veto_response', { accept: false })}>
              Reject
            </button>
          </div>
        </Panel>
      );

    case 'executive_action': {
      const power = game.pendingPower!;
      if (!isPresident) return <Panel title={`Presidential power: ${POWER_TEXT[power]}`}>Waiting for President {president} to use their power…</Panel>;
      if (power === 'peek') {
        return (
          <Panel title="Peek at the top 3 policies">
            <p>These are the next 3 policies (left to right). Only you can see them.</p>
            <Hand cards={me.peek} />
            <button onClick={() => act('end_peek')}>Done</button>
          </Panel>
        );
      }
      const hint = {
        investigate: 'Choose a player to investigate their party membership (each player can only be investigated once).',
        special_election: 'Choose a player to be the next presidential candidate.',
        execute: 'Choose a player to execute. If they are Hitler, the Liberals win.',
      }[power];
      return (
        <Panel title={`Presidential power: ${POWER_TEXT[power]}`}>
          <p>{hint}</p>
          {selected && (
            <button className={power === 'execute' ? 'danger' : ''} onClick={() => confirm('use_power')}>
              {POWER_TEXT[power]}: {name(selected)}
            </button>
          )}
        </Panel>
      );
    }

    default:
      return null;
  }
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="panel action-panel">
      <h2>{title}</h2>
      {children}
    </section>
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
