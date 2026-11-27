import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import OverviewPage from "@/app/overview/page";
import { useSimulationStore } from "@/stores/simulationStore";

describe("OverviewPage", () => {
  beforeEach(() => {
    useSimulationStore.setState({
      simulation: {
        id: "sim-1",
        name: "Bengaluru Urban Energy Test",
        seed: 20261127,
        status: "paused",
        tick: 5,
        tick_duration_ms: 1000,
        speed_multiplier: 1,
        operating_mode: "OBSERVE_ONLY",
        simulated_time: "2026-11-27T06:00:05Z",
        behind_ms: 0,
        total_demand_kw: 4120.5,
        total_solar_kw: 620.0,
        total_battery_power_kw: -50.0,
        net_import_kw: 3450.5,
        renewable_share_pct: 15.05,
        avg_battery_soc: 0.55,
        peak_demand_kw: 4200.0,
        active_event_count: 1,
        current_weather: null,
        zones: [
          {
            id: "z-1",
            name: "Residential",
            zone_type: "residential",
            latitude: 12.98,
            longitude: 77.58,
            base_demand_kw: 1200,
            max_capacity_kw: 2600,
            population_or_occupancy: 18500,
            current_demand_kw: 1050.5,
            baseline_kw: 980.0,
            stochastic_kw: 20.5,
            event_kw: 50.0,
            provenance: "synthetic",
          },
        ],
        active_events: [],
        recent_history: [
          {
            tick: 4,
            simulated_time: "2026-11-27T06:00:04Z",
            total_demand_kw: 4050,
            peak_demand_kw: 4200,
            zone_demands_kw: { "z-1": 1000 },
            active_event_count: 0,
          },
          {
            tick: 5,
            simulated_time: "2026-11-27T06:00:05Z",
            total_demand_kw: 4120.5,
            peak_demand_kw: 4200,
            zone_demands_kw: { "z-1": 1050.5 },
            active_event_count: 1,
          },
        ],
      },
      backendHealth: {
        status: "ok",
        service: "DWELLO",
        version: "0.1.0",
        environment: "test",
        database_connected: true,
        database_status: "connected",
        simulation_only: true,
        timestamp_utc: "2026-11-27T12:00:00Z",
      },
      healthError: null,
      healthLoading: false,
      actionError: null,
      actionPending: false,
      refreshHealth: vi.fn(),
      initOrAttachSimulation: vi.fn(),
    });
  });

  it("renders live simulation demand and zone decomposition", () => {
    render(<OverviewPage />);
    expect(screen.getByText("System Overview")).toBeInTheDocument();
    expect(screen.getByText("4120.5 kW")).toBeInTheDocument();
    expect(screen.getByText("620.0 kW")).toBeInTheDocument();
    expect(screen.getByText("Residential")).toBeInTheDocument();
  });
});
