import { useEffect, useRef, useState } from "react";
import type { NsEvent } from "./api";

/** Subscribes to live events of one run (or all runs) with automatic reconnect. */
export function useEvents(runId: string | null | undefined, onEvent: (e: NsEvent) => void): boolean {
  const [connected, setConnected] = useState(false);
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (runId === undefined || typeof WebSocket === "undefined") return;
    let ws: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const path = runId ? `/ws/runs/${runId}` : "/ws/events";
    const connect = () => {
      ws = new WebSocket(`${proto}://${location.host}${path}`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (m) => {
        try {
          const e = JSON.parse(m.data) as NsEvent;
          if (e.type !== "heartbeat") handler.current(e);
        } catch {
          /* ignore */
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) retry = setTimeout(connect, 1500);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      ws?.close();
    };
  }, [runId]);
  return connected;
}
