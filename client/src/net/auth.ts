import { DiscordSDK } from '@discord/embedded-app-sdk';
import type { User } from '../types';

export interface Session {
  token: string;
  user: User;
  channelId: string;
}

const clientId = import.meta.env.VITE_DISCORD_CLIENT_ID as string;
const DEV_SESSION_KEY = 'sh-dev-session';

/** Discord launches activities with ?frame_id=...; a plain browser tab has none. */
export const isEmbedded = new URLSearchParams(window.location.search).has('frame_id');

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
  return data as T;
}

export async function fetchConfig(): Promise<{ allowDevLogin: boolean }> {
  const resp = await fetch('/api/config');
  if (!resp.ok) throw new Error(`Cannot reach the server (HTTP ${resp.status})`);
  return resp.json();
}

export async function discordLogin(): Promise<Session> {
  const sdk = new DiscordSDK(clientId);
  await sdk.ready();
  const { code } = await sdk.commands.authorize({
    client_id: clientId,
    response_type: 'code',
    state: '',
    prompt: 'none',
    scope: ['identify', 'guilds'],
  });
  const { accessToken, sessionToken, user } = await postJson<{
    accessToken: string;
    sessionToken: string;
    user: User;
  }>('/api/auth/discord', { code });
  const auth = await sdk.commands.authenticate({ access_token: accessToken });
  if (!auth) throw new Error('Discord authenticate failed');
  return { token: sessionToken, user, channelId: sdk.channelId ?? '' };
}

/** Restore a dev session saved in this tab (sessionStorage is per tab, so tabs = players). */
export async function restoreDevSession(): Promise<Session | null> {
  let saved: Session | null = null;
  try {
    const raw = sessionStorage.getItem(DEV_SESSION_KEY);
    saved = raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
  if (!saved) return null;
  const resp = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${saved.token}` } });
  if (!resp.ok) {
    clearDevSession();
    return null;
  }
  return saved;
}

export async function devLogin(name: string): Promise<Session> {
  const { sessionToken, user } = await postJson<{ sessionToken: string; user: User }>('/api/auth/dev', { name });
  const session: Session = { token: sessionToken, user, channelId: 'dev' };
  try {
    sessionStorage.setItem(DEV_SESSION_KEY, JSON.stringify(session));
  } catch {
    /* storage unavailable: session just won't survive reloads */
  }
  return session;
}

export function clearDevSession(): void {
  try {
    sessionStorage.removeItem(DEV_SESSION_KEY);
  } catch {
    /* ignore */
  }
}
