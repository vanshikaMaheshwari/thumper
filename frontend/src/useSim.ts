import { useEffect, useRef, useState } from "react";
import type { InitMsg, SimEvent, StatusMsg, Terrain, TickMsg } from "./types";

export interface SimState {
  connected: boolean;
  paused: boolean;
  terrain: Terrain | null;
  model: string;
  frame: TickMsg | null;
  log: SimEvent[];
}

/** Live connection to the backend tick stream, with automatic reconnect. */
export function useSim(): SimState {
  const [state, setState] = useState<SimState>({ connected: false, paused: false, terrain: null, model: "", frame: null, log: [] });
  const retry = useRef(0);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let timer: number | undefined;
    let closed = false;

    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${proto}://${location.host}/ws`);
      socket.onopen = () => {
        retry.current = 0;
        setState((s) => ({ ...s, connected: true }));
      };
      socket.onmessage = (ev) => {
        const msg = JSON.parse(ev.data) as InitMsg | TickMsg | StatusMsg;
        setState((s) => {
          if (msg.type === "status") return { ...s, paused: msg.paused };
          if (msg.type === "init") {
            const { terrain, model, paused, ...rest } = msg;
            return { connected: true, paused: !!paused, terrain, model, frame: { ...rest, type: "tick" }, log: [] };
          }
          const log = msg.events.length ? [...[...msg.events].reverse(), ...s.log].slice(0, 60) : s.log;
          return { ...s, frame: msg, log };
        });
      };
      socket.onclose = () => {
        setState((s) => ({ ...s, connected: false }));
        if (!closed) {
          const delay = Math.min(5000, 500 * 2 ** retry.current++);
          timer = window.setTimeout(connect, delay);
        }
      };
    };

    connect();
    return () => {
      closed = true;
      window.clearTimeout(timer);
      socket?.close();
    };
  }, []);

  return state;
}
