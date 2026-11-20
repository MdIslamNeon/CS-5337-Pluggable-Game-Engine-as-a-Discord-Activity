import { useEffect, useRef, useState } from 'react';
import { img } from '../assets';
import { devLogin, discordLogin, fetchConfig, isEmbedded, restoreDevSession, type Session } from '../net/auth';

export default function LoginScreen({ onLogin }: { onLogin: (s: Session) => void }) {
  const [status, setStatus] = useState<'loading' | 'form' | 'error'>('loading');
  const [error, setError] = useState('');
  const [allowDev, setAllowDev] = useState(false);
  const [name, setName] = useState('');
  const started = useRef(false);

  const runDiscordLogin = () => {
    setStatus('loading');
    discordLogin()
      .then(onLogin)
      .catch((e: Error) => {
        console.error(e);
        setError(`Discord sign-in failed: ${e.message}. Please check your .env settings.`);
        setStatus('error');
      });
  };

  useEffect(() => {
    if (started.current) return; // StrictMode runs effects twice in dev
    started.current = true;
    if (isEmbedded) {
      runDiscordLogin();
      return;
    }
    (async () => {
      try {
        const saved = await restoreDevSession();
        if (saved) return onLogin(saved);
        const cfg = await fetchConfig();
        setAllowDev(cfg.allowDevLogin);
        setStatus('form');
      } catch (e) {
        setError((e as Error).message);
        setStatus('error');
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const submitDev = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    devLogin(name)
      .then(onLogin)
      .catch((err: Error) => setError(err.message));
  };

  return (
    <div className="login">
      <img className="login-cover" src={img.cover} alt="Secret Hitler" />
      {status === 'loading' && <p>Signing in…</p>}
      {status === 'error' && (
        <div className="panel">
          <p className="error-text">{error}</p>
          {isEmbedded && <button onClick={runDiscordLogin}>Retry</button>}
        </div>
      )}
      {status === 'form' &&
        (allowDev ? (
          <form className="panel login-form" onSubmit={submitDev}>
            <p>Local dev mode (not running inside Discord). Each browser tab is one player.</p>
            <input
              autoFocus
              maxLength={24}
              placeholder="Enter a nickname"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <button type="submit" disabled={!name.trim()}>
              Enter lobby
            </button>
            {error && <p className="error-text">{error}</p>}
          </form>
        ) : (
          <div className="panel">
            <p>Please launch this Activity from Discord.</p>
            <p className="muted">For local testing, set ALLOW_DEV_LOGIN=true in .env.</p>
          </div>
        ))}
    </div>
  );
}
