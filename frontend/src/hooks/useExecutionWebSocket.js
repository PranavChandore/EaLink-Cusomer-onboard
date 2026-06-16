import { useEffect, useRef, useCallback } from 'react';
import { useExecutionStore } from '../store';

export const useExecutionWebSocket = (executionId) => {
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const handleEvent = useExecutionStore((s) => s.handleEvent);
  const clearLive = useExecutionStore((s) => s.clearLive);

  const connect = useCallback(() => {
    if (!executionId) return;

    // Only clear live events on initial connection, not on reconnection
    if (reconnectAttemptsRef.current === 0) {
      clearLive();
    }

    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const wsUrl = `${protocol}://${window.location.host}/ws/executions/${executionId}`;
    console.log(`[WS] Connecting to ${wsUrl} (attempt ${reconnectAttemptsRef.current + 1})...`);
    
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log('[WS] Connected to execution', executionId);
      reconnectAttemptsRef.current = 0; // reset reconnect attempts
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
    };

    ws.onmessage = (msg) => {
      try {
        const event = JSON.parse(msg.data);
        handleEvent(event, executionId);
      } catch (e) {
        console.warn('[WS] Parse error:', e);
      }
    };

    ws.onerror = (e) => {
      console.warn('[WS] Error:', e);
    };

    ws.onclose = (e) => {
      console.log('[WS] Disconnected from execution', executionId, 'reason:', e.reason);
      wsRef.current = null;

      // Auto-reconnect with exponential backoff if not closed cleanly
      if (e.code !== 1000 && e.code !== 1001 && executionId) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 10000);
        console.log(`[WS] Reconnecting in ${delay}ms...`);
        reconnectAttemptsRef.current += 1;
        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, delay);
      }
    };
  }, [executionId, clearLive, handleEvent]);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    reconnectAttemptsRef.current = 0;
    if (wsRef.current) {
      wsRef.current.close(1000, 'Component unmounted');
      wsRef.current = null;
    }
  }, []);

  useEffect(() => {
    connect();
    return disconnect;
  }, [executionId, connect, disconnect]);

  return { disconnect };
};
