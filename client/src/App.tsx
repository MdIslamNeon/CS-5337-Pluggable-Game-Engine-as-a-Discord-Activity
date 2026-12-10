import { useCallback, useEffect, useMemo, useState } from 'react';
import { clearDevSession, type Session } from './net/auth';
import { GameSocket } from './net/socket';
import { AppContext, type AppContextValue, type AppState } from './store';
import LoginScreen from './screens/LoginScreen';
import LobbyScreen from './screens/LobbyScreen';
import WaitingRoom from './screens/WaitingRoom';
import GameScreen from './screens/GameScreen';
import RoleBriefing from './components/RoleBriefing';

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const logout = useCallback(() => {
    clearDevSession();
    setSession(null);
  }, []);

  if (!session) return <LoginScreen onLogin={setSession} />;
  return <Connected key={session.token} session={session} onLogout={logout} />;
}

interface Toast {
  id: number;
  text: string;
}

function Connected({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const socket = useMemo(() => new GameSocket(session.token, session.channelId), [session]);
  const [state, setState] = useState<AppState>({
    user: session.user,
    connected: false,
    rooms: [],
    room: null,
    game: null,
  });
  const [toasts, setToasts] = useState<Toast[]>([]);

  useEffect(() => {
    const offMsg = socket.onMessage((msg) => {
      switch (msg.type) {
        case 'session':
          setState((s) => ({ ...s, user: msg.data.user }));
          break;
        case 'lobby.rooms':
          setState((s) => ({ ...s, rooms: msg.data.rooms }));
          break;
        case 'room.state':
          setState((s) => ({ ...s, room: msg.data.room, game: msg.data.game }));
          break;
        case 'error': {
          const toast = { id: Date.now() + Math.random(), text: msg.data.message };
          setToasts((t) => [...t, toast]);
          window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== toast.id)), 4000);
          break;
        }
      }
    });
    const offStatus = socket.onStatus(async (connected) => {
      setState((s) => ({ ...s, connected }));
      if (!connected) {
        // If the session expired (e.g. server restarted) go back to login.
        const resp = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${session.token}` } }).catch(
          () => null,
        );
        if (resp && resp.status === 401) {
          socket.close();
          onLogout();
        }
      }
    });
    socket.connect();
    return () => {
      offMsg();
      offStatus();
      socket.close();
    };
  }, [socket, session.token, onLogout]);

  const value: AppContextValue = useMemo(
    () => ({
      ...state,
      send: (m) => socket.send(m),
      act: (action, payload = {}) => socket.send({ type: 'game.action', data: { action, payload } }),
      logout: () => {
        socket.close();
        onLogout();
      },
    }),
    [state, socket, onLogout],
  );

  let screen;
  if (!state.room) screen = <LobbyScreen />;
  else if (!state.game) screen = <WaitingRoom />;
  else
    screen = (
      <>
        <GameScreen />
        <RoleBriefing />
      </>
    );

  return (
    <AppContext.Provider value={value}>
      {!state.connected && <div className="banner">Connecting to server…</div>}
      {screen}
      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className="toast">
            {t.text}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}
