import { useEffect, useRef, useState } from 'react';
import { useApp } from '../store';
import { portrait, roleCard } from '../assets';
import type { GameView, Power, Role } from '../types';
import './RoleBriefing.css';

const POWER_TEXT: Record<Power, string> = {
  investigate: 'the President checks one player’s party membership',
  special_election: 'the President picks the next presidential candidate',
  peek: 'the President sees the top three policies',
  execute: 'the President executes a player',
};

const TITLE: Record<Role, string> = {
  liberal: 'You are a Liberal',
  fascist: 'You are a Fascist',
  hitler: 'You are Hitler',
};

function guide(role: Role, playerCount: number) {
  const hitlerKnows = playerCount <= 6;
  switch (role) {
    case 'liberal':
      return {
        win: 'Enact 5 Liberal policies, or execute Hitler.',
        tips: [
          'You don’t know anyone’s role. Watch how people vote and what they claim to have drawn.',
          'Share what you saw as President or Chancellor, honestly. Your information is your team’s weapon.',
          'After 3 Fascist policies, only elect a Chancellor you trust not to be Hitler.',
        ],
      };
    case 'fascist':
      return {
        win: 'Enact 6 Fascist policies, or get Hitler elected Chancellor after 3 Fascist policies.',
        tips: [
          hitlerKnows ? 'Hitler knows who you are too.' : 'Hitler doesn’t know who you are. Signal carefully.',
          'Act like a Liberal until it pays off. Blame bad draws and sow doubt about others.',
          'Protect Hitler. If Hitler is executed, your team loses.',
        ],
      };
    case 'hitler':
      return {
        win: 'Get elected Chancellor after 3 Fascist policies, or have your team enact 6 Fascist policies.',
        tips: [
          hitlerKnows ? 'You know your Fascist teammate.' : 'You don’t know your Fascists. Look for players quietly helping you.',
          'Look like the most trustworthy Liberal at the table.',
          'Stay alive. If you are executed, the Liberals win.',
        ],
      };
  }
}

function isFresh(game: GameView) {
  return game.phase === 'nomination' && !game.lastElection && game.liberalPolicies + game.fascistPolicies === 0;
}

export default function RoleBriefing() {
  const { game } = useApp();
  // Opens by itself only at the start of a game; later it is opened by the button.
  const [open, setOpen] = useState(() => !!game && isFresh(game));
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (open && !el.open) el.showModal();
    if (!open && el.open) el.close();
  }, [open]);

  const me = game?.me;
  if (!game || !me) return null; // spectators get no briefing

  const seat = game.players.find((p) => p.id === me.id)?.seat ?? 0;
  // Only roles the server chose to reveal to this player are non-null.
  const known = game.players.filter((p) => p.id !== me.id && p.role);
  const { win, tips } = guide(me.role, game.players.length);

  return (
    <>
      <button type="button" className="briefing-open" onClick={() => setOpen(true)}>
        My role
      </button>
      <dialog ref={dialog} className={`briefing briefing-${me.party}`} onClose={() => setOpen(false)}>
        <header>
          <img src={roleCard(me.role, seat)} alt="" />
          <div>
            <h2>{TITLE[me.role]}</h2>
            <p>{win}</p>
          </div>
        </header>

        {known.length > 0 && (
          <section>
            <h3>Who you know</h3>
            <ul className="briefing-team">
              {known.map((p) => (
                <li key={p.id}>
                  <img src={portrait(p.avatar)} alt="" />
                  {p.name} ({p.role === 'hitler' ? 'Hitler' : p.role})
                </li>
              ))}
            </ul>
          </section>
        )}

        <section>
          <h3>How to play it</h3>
          <ul>
            {tips.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </section>

        <details>
          <summary>Rules for this {game.players.length}-player game</summary>
          <p>
            The President nominates a Chancellor and everyone votes. If it passes, the President draws 3 policies and
            discards 1, then the Chancellor enacts 1 of the other 2. Three failed elections in a row enact the top policy.
          </p>
          <ul>
            {game.powers.map(
              (power, i) =>
                power && (
                  <li key={i}>
                    Fascist policy {i + 1}: {POWER_TEXT[power]}.
                  </li>
                ),
            )}
            <li>After 5 Fascist policies, the Chancellor and President can agree to veto.</li>
          </ul>
        </details>

        <form method="dialog">
          <button type="submit">Got it</button>
        </form>
      </dialog>
    </>
  );
}
