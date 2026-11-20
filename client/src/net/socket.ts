import type { ClientMessage, ServerMessage } from '../types';

type Listener = (msg: ServerMessage) => void;
type StatusListener = (connected: boolean) => void;

/** WebSocket client with automatic reconnect and heartbeat. */
export class GameSocket {
  private ws: WebSocket | null = null;
  private listeners = new Set<Listener>();
  private statusListeners = new Set<StatusListener>();
  private retry = 0;
  private closedByUser = false;
  private heartbeat: number | undefined;
  private reconnectTimer: number | undefined;

  constructor(
    private token: string,
    private channelId: string,
  ) {}

  connect(): void {
    this.closedByUser = false;
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const params = new URLSearchParams({ token: this.token, channelId: this.channelId });
    const ws = new WebSocket(`${proto}://${window.location.host}/api/ws?${params}`);
    this.ws = ws;

    ws.onopen = () => {
      this.retry = 0;
      this.statusListeners.forEach((l) => l(true));
      this.heartbeat = window.setInterval(() => this.send({ type: 'ping' }), 25_000);
    };
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data) as ServerMessage;
        this.listeners.forEach((l) => l(msg));
      } catch {
        console.warn('bad message', event.data);
      }
    };
    ws.onclose = () => {
      window.clearInterval(this.heartbeat);
      this.statusListeners.forEach((l) => l(false));
      if (this.closedByUser) return;
      const delay = Math.min(1000 * 2 ** this.retry, 10_000);
      this.retry += 1;
      this.reconnectTimer = window.setTimeout(() => this.connect(), delay);
    };
  }

  close(): void {
    this.closedByUser = true;
    window.clearTimeout(this.reconnectTimer);
    window.clearInterval(this.heartbeat);
    this.ws?.close();
  }

  send(msg: ClientMessage): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(msg));
    }
  }

  onMessage(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  onStatus(listener: StatusListener): () => void {
    this.statusListeners.add(listener);
    return () => this.statusListeners.delete(listener);
  }
}
