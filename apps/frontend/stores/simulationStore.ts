import { create } from "zustand";
import {
  cancelEvent as apiCancelEvent,
  createSimulation,
  fetchHealth,
  injectEvent as apiInjectEvent,
  listEvents,
  listSimulations,
  pauseSimulation,
  resetSimulation,
  setOperatingMode as apiSetOperatingMode,
  setSimulationSpeed,
  startSimulation,
  stepSimulation,
  type HealthStatus,
  type SimulationEvent,
  type SimulationState,
} from "@/services/api";

export interface TickDeltaPayload {
  type: "simulation.tick";
  simulation_id: string;
  status: string;
  operating_mode: SimulationState["operating_mode"];
  speed_multiplier: number;
  behind_ms: number;
  tick: number;
  simulated_time: string;
  total_demand_kw: number;
  total_solar_kw?: number;
  total_battery_power_kw?: number;
  net_import_kw?: number;
  renewable_share_pct?: number;
  avg_battery_soc?: number;
  current_weather?: SimulationState["current_weather"];
  peak_demand_kw: number;
  zone_demands_kw: Record<string, number>;
  active_event_count: number;
  zones: Array<{
    id: string;
    name: string;
    zone_type: string;
    current_demand_kw: number;
    baseline_kw: number;
    stochastic_kw: number;
    event_kw: number;
  }>;
}

interface SimulationStoreState {
  simulation: SimulationState | null;
  events: SimulationEvent[];
  selectedZoneId: string | null;
  wsConnected: boolean;
  backendHealth: HealthStatus | null;
  healthError: string | null;
  healthLoading: boolean;
  actionError: string | null;
  actionPending: boolean;
  refreshHealth: () => Promise<void>;
  initOrAttachSimulation: () => Promise<void>;
  refreshEvents: () => Promise<void>;
  start: () => Promise<void>;
  pause: () => Promise<void>;
  step: () => Promise<void>;
  reset: () => Promise<void>;
  setSpeed: (speed: number) => Promise<void>;
  setOperatingMode: (mode: SimulationState["operating_mode"]) => Promise<void>;
  injectEvent: (payload: {
    event_type: string;
    affected_zone_id: string | null;
    severity: number;
    start_tick: number | null;
    duration_ticks: number;
  }) => Promise<void>;
  cancelEvent: (eventId: string) => Promise<void>;
  setSelectedZoneId: (zoneId: string | null) => void;
  setWsConnected: (connected: boolean) => void;
  applySnapshot: (sim: SimulationState) => void;
  applyTickDelta: (delta: TickDeltaPayload) => void;
}

export const useSimulationStore = create<SimulationStoreState>((set, get) => ({
  simulation: null,
  events: [],
  selectedZoneId: null,
  wsConnected: false,
  backendHealth: null,
  healthError: null,
  healthLoading: false,
  actionError: null,
  actionPending: false,

  refreshHealth: async () => {
    set({ healthLoading: true, healthError: null });
    try {
      const health = await fetchHealth();
      set({ backendHealth: health, healthLoading: false });
    } catch (err) {
      set({
        backendHealth: null,
        healthError: err instanceof Error ? err.message : "Backend unreachable",
        healthLoading: false,
      });
    }
  },

  initOrAttachSimulation: async () => {
    set({ actionError: null });
    try {
      const existing = await listSimulations();
      const sim =
        existing.length > 0 ? existing[0] : await createSimulation();
      const events = await listEvents(sim.id);
      set({ simulation: sim, events });
    } catch (err) {
      set({
        actionError:
          err instanceof Error ? err.message : "Failed to initialize simulation",
      });
    }
  },

  refreshEvents: async () => {
    const sim = get().simulation;
    if (!sim) return;
    try {
      const events = await listEvents(sim.id);
      set({ events });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Failed to load events",
      });
    }
  },

  start: async () => {
    const sim = get().simulation;
    if (!sim) return;
    set({ actionPending: true, actionError: null });
    try {
      const updated = await startSimulation(sim.id);
      set({ simulation: updated, actionPending: false });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Start failed",
        actionPending: false,
      });
    }
  },

  pause: async () => {
    const sim = get().simulation;
    if (!sim) return;
    set({ actionPending: true, actionError: null });
    try {
      const updated = await pauseSimulation(sim.id);
      set({ simulation: updated, actionPending: false });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Pause failed",
        actionPending: false,
      });
    }
  },

  step: async () => {
    const sim = get().simulation;
    if (!sim) return;
    set({ actionPending: true, actionError: null });
    try {
      const updated = await stepSimulation(sim.id);
      const events = await listEvents(sim.id);
      set({ simulation: updated, events, actionPending: false });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Step failed",
        actionPending: false,
      });
    }
  },

  reset: async () => {
    const sim = get().simulation;
    if (!sim) return;
    set({ actionPending: true, actionError: null });
    try {
      const updated = await resetSimulation(sim.id);
      const events = await listEvents(sim.id);
      set({ simulation: updated, events, actionPending: false });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Reset failed",
        actionPending: false,
      });
    }
  },

  setSpeed: async (speed) => {
    const sim = get().simulation;
    if (!sim) return;
    try {
      const updated = await setSimulationSpeed(sim.id, speed);
      set({ simulation: updated });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Speed update failed",
      });
    }
  },

  setOperatingMode: async (mode) => {
    const sim = get().simulation;
    if (!sim) return;
    try {
      const updated = await apiSetOperatingMode(sim.id, mode);
      set({ simulation: updated });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Mode update failed",
      });
    }
  },

  injectEvent: async (payload) => {
    const sim = get().simulation;
    if (!sim) return;
    set({ actionPending: true, actionError: null });
    try {
      await apiInjectEvent(sim.id, payload);
      const events = await listEvents(sim.id);
      set({ events, actionPending: false });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Event injection failed",
        actionPending: false,
      });
    }
  },

  cancelEvent: async (eventId) => {
    const sim = get().simulation;
    if (!sim) return;
    try {
      await apiCancelEvent(sim.id, eventId);
      const events = await listEvents(sim.id);
      set({ events });
    } catch (err) {
      set({
        actionError: err instanceof Error ? err.message : "Cancel event failed",
      });
    }
  },

  setSelectedZoneId: (zoneId) => set({ selectedZoneId: zoneId }),

  setWsConnected: (connected) => set({ wsConnected: connected }),

  applySnapshot: (sim) => set({ simulation: sim }),

  applyTickDelta: (delta) =>
    set((state) => {
      const current = state.simulation;
      if (!current || current.id !== delta.simulation_id) return state;

      const deltaZoneMap = new Map(delta.zones.map((z) => [z.id, z]));
      const updatedZones = current.zones.map((z) => {
        const dz = deltaZoneMap.get(z.id);
        return dz
          ? {
              ...z,
              current_demand_kw: dz.current_demand_kw,
              baseline_kw: dz.baseline_kw,
              stochastic_kw: dz.stochastic_kw,
              event_kw: dz.event_kw,
            }
          : z;
      });

      const nextHistory = [
        ...current.recent_history,
        {
          tick: delta.tick,
          simulated_time: delta.simulated_time,
          total_demand_kw: delta.total_demand_kw,
          peak_demand_kw: delta.peak_demand_kw,
          zone_demands_kw: delta.zone_demands_kw,
          active_event_count: delta.active_event_count,
        },
      ].slice(-120);

      return {
        simulation: {
          ...current,
          status: delta.status,
          operating_mode: delta.operating_mode,
          speed_multiplier: delta.speed_multiplier,
          behind_ms: delta.behind_ms,
          tick: delta.tick,
          simulated_time: delta.simulated_time,
          total_demand_kw: delta.total_demand_kw,
          total_solar_kw: delta.total_solar_kw ?? current.total_solar_kw,
          total_battery_power_kw:
            delta.total_battery_power_kw ?? current.total_battery_power_kw,
          net_import_kw: delta.net_import_kw ?? current.net_import_kw,
          renewable_share_pct:
            delta.renewable_share_pct ?? current.renewable_share_pct,
          avg_battery_soc: delta.avg_battery_soc ?? current.avg_battery_soc,
          current_weather: delta.current_weather ?? current.current_weather,
          peak_demand_kw: delta.peak_demand_kw,
          active_event_count: delta.active_event_count,
          zones: updatedZones,
          recent_history: nextHistory,
        },
      };
    }),
}));
