import { createContext, useContext } from 'react';
import type { ClientMessage, GameView, RoomDetail, RoomSummary, User } from './types';

export interface AppState {
  user: User;
  connected: boolean;
  rooms: RoomSummary[];
  room: RoomDetail | null;
  game: GameView | null;
}

export interface AppContextValue extends AppState {
  send: (msg: ClientMessage) => void;
  act: (action: string, payload?: Record<string, unknown>) => void;
  logout: () => void;
}

export const AppContext = createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp outside AppContext');
  return ctx;
}
