import { useEffect, useRef, useState } from 'react';
import { useApp } from '../store';
import { portrait, roleCard } from '../assets';
import type { GameView, Role } from '../types';
import './RoleBriefing.css';

const TITLE: Record<Role, string> = {
  liberal: 'You are a Liberal',
  fascist: 'You are a Fascist',
  hitler: 'You are Hitler',
};

const OBJECTIVE: Record<Role, string> = {
  liberal: 'Enact 5 Liberal policies or execute Hitler.',
  fascist: 'Enact 6 Fascist policies or get Hitler elected Chancellor after 3 of them.',
  hitler: 'Stay hidden, and get elected Chancellor after 3 Fascist policies (or reach 6).',
};

function isFresh(game: GameView) {
  return game.phase === 'nomination' && !game.lastElection && game.liberalPolicies + game.fascistPolicies === 0;
}

export default function RoleBriefing() {
  const { game } = useApp();
  // Opens only at the start of a game.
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

  return (
    <dialog ref={dialog} className={`briefing briefing-${me.party}`} onClose={() => setOpen(false)}>
      <header>
        <img src={roleCard(me.role, seat)} alt="" />
        <div>
          <h2>{TITLE[me.role]}</h2>
          <p>{OBJECTIVE[me.role]}</p>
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

      <form method="dialog">
        <button type="submit">Got it</button>
      </form>
    </dialog>
  );
}
