import { useEffect, useRef, useState, useCallback } from 'react';
import { tokenStorage } from '@/api/client';

export type WSStatus = 'connecting' | 'open' | 'closed' | 'error';

interface UseWebSocketOptions {
  onMessage?: (data: unknown) => void;
  enabled?: boolean;
  reconnect?: boolean;
  reconnectDelayMs?: number;
}

/** Build a ws:// URL from VITE_API_URL or the current page origin. */
export function buildWsUrl(path: string): string {
  const base = import.meta.env.VITE_API_URL || window.location.origin;
  const wsBase = base.replace(/^http/, 'ws').replace(/\/$/, '');
  return `${wsBase}${path}`;
}

/**
 * Subscribe to a Channels WebSocket endpoint.
 *
 * The JWT is appended as `?token=...` because the backend JWTAuthMiddleware
 * (apps/chat/middleware.py) reads it from the query string.
 */
export function useWebSocket(path: string | null, options: UseWebSocketOptions = {}) {
  const { onMessage, enabled = true, reconnect = true, reconnectDelayMs = 2000 } = options;
  const [status, setStatus] = useState<WSStatus>('closed');
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<number | null>(null);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  const connect = useCallback(() => {
    if (!path || !enabled) return;
    const token = tokenStorage.getAccess();
    if (!token) return;

    const url = `${buildWsUrl(path)}?token=${encodeURIComponent(token)}`;
    setStatus('connecting');

    let ws: WebSocket;
    try {
      ws = new WebSocket(url);
    } catch {
      setStatus('error');
      return;
    }
    wsRef.current = ws;

    ws.onopen = () => setStatus('open');
    ws.onclose = (ev) => {
      setStatus('closed');
      // 4401 = bad token, 4403 = forbidden — do not auto-reconnect on these.
      if (reconnect && ev.code !== 4401 && ev.code !== 4403 && ev.code !== 4404) {
        reconnectTimer.current = window.setTimeout(connect, reconnectDelayMs);
      }
    };
    ws.onerror = () => setStatus('error');
    ws.onmessage = (ev) => {
      if (!onMessageRef.current) return;
      try {
        onMessageRef.current(JSON.parse(ev.data));
      } catch {
        // ignore non-JSON
      }
    };
  }, [path, enabled, reconnect, reconnectDelayMs]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimer.current) {
        clearTimeout(reconnectTimer.current);
        reconnectTimer.current = null;
      }
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [connect]);

  const send = useCallback((payload: unknown) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(typeof payload === 'string' ? payload : JSON.stringify(payload));
      return true;
    }
    return false;
  }, []);

  return { status, send };
}
