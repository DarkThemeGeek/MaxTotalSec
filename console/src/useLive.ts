import { useEffect, useRef, useState } from "react";
import { streamUrl, type Action, type Incident, type SecEvent } from "./api";

export type LiveMessage =
  | { type: "event"; data: SecEvent }
  | { type: "incident"; data: Incident & { is_new?: boolean } }
  | { type: "action"; data: Partial<Action> & { action_id?: string } };

/** WebSocket live feed with automatic reconnect. Calls onMessage for every message. */
export function useLive(token: string, onMessage: (m: LiveMessage) => void) {
  const [connected, setConnected] = useState(false);
  const handler = useRef(onMessage);
  handler.current = onMessage;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let retry: number | undefined;
    let stopped = false;

    const connect = () => {
      ws = new WebSocket(streamUrl(token));
      ws.onopen = () => setConnected(true);
      ws.onmessage = (e) => {
        try {
          handler.current(JSON.parse(e.data) as LiveMessage);
        } catch {
          /* ignore malformed messages */
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!stopped) retry = window.setTimeout(connect, 2000);
      };
    };
    connect();
    return () => {
      stopped = true;
      window.clearTimeout(retry);
      ws?.close();
    };
  }, [token]);

  return connected;
}
