// Mirrors the JSON produced by server/app (lobby + game_core/secret_hitler views).

export interface User {
  id: string;
  name: string;
  avatar: string;
  is_dev: boolean;
  is_bot: boolean;
}

export type RoomStatus = 'waiting' | 'playing' | 'finished';

export interface RoomSummary {
  id: string;
  name: string;
  hostId: string;
  gameType: string;
  status: RoomStatus;
  playerCount: number;
  botCount: number;
  minPlayers: number;
  maxPlayers: number;
}

export interface RoomMember extends User {
  isHost: boolean;
  inGame: boolean;
  online: boolean;
}

export interface RoomDetail extends RoomSummary {
  members: RoomMember[];
}

export type Role = 'liberal' | 'fascist' | 'hitler';
export type Party = 'liberal' | 'fascist';
export type Policy = 'liberal' | 'fascist';
export type Power = 'investigate' | 'special_election' | 'peek' | 'execute';
export type Track = '5-6' | '7-8' | '9-10';
export type Phase =
  | 'nomination'
  | 'election'
  | 'president_discard'
  | 'chancellor_discard'
  | 'veto_response'
  | 'executive_action'
  | 'game_over';

export interface GamePlayer {
  id: string;
  name: string;
  avatar: string;
  seat: number;
  alive: boolean;
  role: Role | null;
  hasVoted: boolean;
}

export interface Me {
  id: string;
  role: Role;
  party: Party;
  alive: boolean;
  hand: Policy[];
  peek: Policy[];
  myVote: boolean | null;
  investigations: { targetId: string; party: Party }[];
}

export interface LogEntry {
  id: number;
  type: string;
  text: string;
}

export interface GameView {
  gameType: 'secret_hitler';
  phase: Phase;
  track: Track;
  powers: (Power | null)[];
  players: GamePlayer[];
  presidentId: string;
  chancellorId: string | null;
  nomineeId: string | null;
  lastPresidentId: string | null;
  lastChancellorId: string | null;
  eligibleChancellorIds: string[];
  investigatedIds: string[];
  liberalPolicies: number;
  fascistPolicies: number;
  electionTracker: number;
  deckCount: number;
  discardCount: number;
  vetoUnlocked: boolean;
  vetoRejected: boolean;
  pendingPower: Power | null;
  lastElection: { presidentId: string; nomineeId: string; votes: Record<string, boolean>; passed: boolean } | null;
  winner: Party | null;
  winReason: string | null;
  log: LogEntry[];
  me: Me | null;
}

export type ServerMessage =
  | { type: 'pong'; data: Record<string, never> }
  | { type: 'session'; data: { user: User } }
  | { type: 'lobby.rooms'; data: { rooms: RoomSummary[] } }
  | { type: 'room.state'; data: { room: RoomDetail | null; game: GameView | null } }
  | { type: 'error'; data: { message: string } };

export type ClientMessage =
  | { type: 'ping' }
  | { type: 'lobby.list' }
  | { type: 'lobby.create'; data: { name?: string; maxPlayers?: number; gameType?: string } }
  | { type: 'lobby.join'; data: { roomId: string } }
  | { type: 'lobby.leave' }
  | { type: 'room.start' }
  | { type: 'room.reset' }
  | { type: 'room.addBot' }
  | { type: 'room.removeBot'; data: { botId: string } }
  | { type: 'game.action'; data: { action: string; payload: Record<string, unknown> } };
