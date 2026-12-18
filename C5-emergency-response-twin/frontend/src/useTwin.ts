import { useEffect, useRef, useState } from "react";
import type { Tick } from "./types";

export function useTwin() {
  const [tick, setTick] = useState<Tick | null>(null);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${location.host}/ws`;
    const ws = new WebSocket(url);
    wsRef.current = ws;
    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onmessage = (ev) => {
      try {
        setTick(JSON.parse(ev.data) as Tick);
      } catch {
        /* ignore */
      }
    };
    return () => ws.close();
  }, []);

  const send = (action: string, extra: Record<string, unknown> = {}) => {
    wsRef.current?.send(JSON.stringify({ action, ...extra }));
  };

  return { tick, connected, send };
}
