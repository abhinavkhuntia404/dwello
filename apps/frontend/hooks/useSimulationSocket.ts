"use client";

import { useEffect } from "react";
import { WS_BASE_URL, type SimulationState } from "@/services/api";
import {
  useSimulationStore,
  type TickDeltaPayload,
} from "@/stores/simulationStore";

export function useSimulationSocket(simId: string | undefined) {
  const applySnapshot = useSimulationStore((s) => s.applySnapshot);
  const applyTickDelta = useSimulationStore((s) => s.applyTickDelta);
  const setWsConnected = useSimulationStore((s) => s.setWsConnected);

  useEffect(() => {
    if (!simId) return;

    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      ws = new WebSocket(`${WS_BASE_URL}/simulations/${simId}`);

      ws.onopen = () => {
        setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data as string) as
            | { type: "simulation.snapshot"; simulation: SimulationState }
            | TickDeltaPayload;
          if (msg.type === "simulation.snapshot") {
            applySnapshot(msg.simulation);
          } else if (msg.type === "simulation.tick") {
            applyTickDelta(msg);
          }
        } catch {
          // Ignore malformed frame
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        if (!disposed) {
          reconnectTimer = setTimeout(connect, 2000);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      disposed = true;
      setWsConnected(false);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [simId, applySnapshot, applyTickDelta, setWsConnected]);
}
