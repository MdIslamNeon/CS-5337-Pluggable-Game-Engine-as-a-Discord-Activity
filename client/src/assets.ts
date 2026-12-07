import portraits, { defaultPortrait } from '@assets/imgs/index';
import type { Party, Policy, Role, Track } from './types';

import boardLiberal from '@assets/imgs/board-liberal.png';
import boardFascist56 from '@assets/imgs/board-fascist-5-6.png';
import boardFascist78 from '@assets/imgs/board-fascist-7-8.png';
import boardFascist910 from '@assets/imgs/board-fascist-9-10.png';
import boardPolicyLiberal from '@assets/imgs/board-policy-liberal.png';
import boardPolicyFascist from '@assets/imgs/board-policy-fascist.png';
import boardTracker from '@assets/imgs/board-tracker.png';
import boardDraw from '@assets/imgs/board-draw.png';
import boardDiscard from '@assets/imgs/board-discard.png';
import policyLiberal from '@assets/imgs/policy-liberal.png';
import policyFascist from '@assets/imgs/policy-fascist.png';
import voteYes from '@assets/imgs/vote-yes.png';
import voteNo from '@assets/imgs/vote-no.png';
import iconJa from '@assets/imgs/player-icon-ja.png';
import iconNein from '@assets/imgs/player-icon-nein.png';
import iconBusy from '@assets/imgs/player-icon-busy.png';
import iconLiberal from '@assets/imgs/player-icon-liberal.png';
import iconFascist from '@assets/imgs/player-icon-fascist.png';
import iconHitler from '@assets/imgs/player-icon-hitler.png';
import partyLiberal from '@assets/imgs/party-membership-liberal.png';
import partyFascist from '@assets/imgs/party-membership-fascist.png';
import partyBack from '@assets/imgs/party-membership.png';
import roleEnvelope from '@assets/imgs/role-envelope-front.png';
import roleHitler from '@assets/imgs/role-hitler.png';
import roleFascist1 from '@assets/imgs/role-fascist-1.png';
import roleFascist2 from '@assets/imgs/role-fascist-2.png';
import roleFascist3 from '@assets/imgs/role-fascist-3.png';
import roleLiberal1 from '@assets/imgs/role-liberal-1.png';
import roleLiberal2 from '@assets/imgs/role-liberal-2.png';
import roleLiberal3 from '@assets/imgs/role-liberal-3.png';
import roleLiberal4 from '@assets/imgs/role-liberal-4.png';
import roleLiberal5 from '@assets/imgs/role-liberal-5.png';
import roleLiberal6 from '@assets/imgs/role-liberal-6.png';
import victoryLiberalHeader from '@assets/imgs/victory-liberal-header.png';
import victoryLiberalFooter from '@assets/imgs/victory-liberal-footer.png';
import victoryFascistHeader from '@assets/imgs/victory-fascist-header.png';
import victoryFascistFooter from '@assets/imgs/victory-fascist-footer.png';
import cover from '@assets/branding/secret-hitler-cover.png';

export const img = {
  boardLiberal,
  boardPolicyLiberal,
  boardPolicyFascist,
  boardTracker,
  boardDraw,
  boardDiscard,
  voteYes,
  voteNo,
  iconJa,
  iconNein,
  iconBusy,
  partyBack,
  roleEnvelope,
  cover,
};

export const fascistBoard: Record<Track, string> = {
  '5-6': boardFascist56,
  '7-8': boardFascist78,
  '9-10': boardFascist910,
};

export const policyCard: Record<Policy, string> = { liberal: policyLiberal, fascist: policyFascist };
export const partyCard: Record<Party, string> = { liberal: partyLiberal, fascist: partyFascist };
export const roleIcon: Record<Role, string> = { liberal: iconLiberal, fascist: iconFascist, hitler: iconHitler };

const liberalRoles = [roleLiberal1, roleLiberal2, roleLiberal3, roleLiberal4, roleLiberal5, roleLiberal6];
const fascistRoles = [roleFascist1, roleFascist2, roleFascist3];

/** Role card art; `variant` (e.g. seat) picks one of the illustrations. */
export function roleCard(role: Role, variant: number): string {
  if (role === 'hitler') return roleHitler;
  const list = role === 'liberal' ? liberalRoles : fascistRoles;
  return list[variant % list.length];
}

export function portrait(key: string): string {
  // Discord users carry a full avatar URL; dev users and bots carry a bundled key.
  if (key.startsWith('http://') || key.startsWith('https://')) return key;
  return portraits[key] ?? portraits[defaultPortrait];
}

export const victory = {
  liberal: { header: victoryLiberalHeader, footer: victoryLiberalFooter },
  fascist: { header: victoryFascistHeader, footer: victoryFascistFooter },
};
