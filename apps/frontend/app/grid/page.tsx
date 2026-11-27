"use client";

import React, { useEffect, useState } from "react";
import {
  fetchGridState,
  type GridBusState,
  type GridLineState,
  type GridPowerFlowState,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

// Deterministic radial layout coordinates for IEEE 33-bus feeder
const BUS_COORDS: Record<number, { x: number; y: number }> = {
  0: { x: 40, y: 120 },
  1: { x: 95, y: 120 },
  2: { x: 150, y: 120 },
  3: { x: 205, y: 120 },
  4: { x: 260, y: 120 },
  5: { x: 315, y: 120 },
  6: { x: 370, y: 120 },
  7: { x: 425, y: 120 },
  8: { x: 480, y: 120 },
  9: { x: 535, y: 120 },
  10: { x: 590, y: 120 },
  11: { x: 645, y: 120 },
  12: { x: 700, y: 120 },
  13: { x: 755, y: 120 },
  14: { x: 810, y: 120 },
  15: { x: 865, y: 120 },
  16: { x: 920, y: 120 },
  17: { x: 975, y: 120 },
  // Lateral 1 (from Bus 1 -> 18..21)
  18: { x: 95, y: 55 },
  19: { x: 150, y: 55 },
  20: { x: 205, y: 55 },
  21: { x: 260, y: 55 },
  // Lateral 2 (from Bus 2 -> 22..24)
  22: { x: 150, y: 195 },
  23: { x: 205, y: 195 },
  24: { x: 260, y: 195 },
  // Lateral 3 (from Bus 5 -> 25..32)
  25: { x: 315, y: 215 },
  26: { x: 370, y: 215 },
  27: { x: 425, y: 215 },
  28: { x: 480, y: 215 },
  29: { x: 535, y: 215 },
  30: { x: 590, y: 215 },
  31: { x: 645, y: 215 },
  32: { x: 700, y: 215 },
};

function statusColor(status: string): string {
  if (status === "violation") return "#C87570";
  if (status === "warning") return "#D6A45B";
  return "#6D9D80";
}

export default function GridPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const selectedZoneId = useSimulationStore((s) => s.selectedZoneId);
  const setSelectedZoneId = useSimulationStore((s) => s.setSelectedZoneId);
  const [grid, setGrid] = useState<GridPowerFlowState | null>(null);
  const [selectedBus, setSelectedBus] = useState<GridBusState | null>(null);
  const [selectedLine, setSelectedLine] = useState<GridLineState | null>(null);
  const [overlay, setOverlay] = useState<"voltage" | "loading" | "violations">(
    "voltage"
  );

  useEffect(() => {
    if (!simulation?.id) return;
    let active = true;
    void fetchGridState(simulation.id)
      .then((data) => {
        if (active) setGrid(data);
      })
      .catch(() => {
        // Handled by empty state
      });
    return () => {
      active = false;
    };
  }, [simulation?.id, simulation?.tick]);

  const busMap = new Map((grid?.buses ?? []).map((b) => [b.bus_id, b]));

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-border pb-5">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            IEEE 33-Bus Distribution Benchmark · 12.66 kV
          </div>
          <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
            Engineering Grid Explorer
          </h1>
          <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
            AC power-flow state across 33 buses and 32 radial lines. Urban zones
            map onto benchmark feeder laterals; click any bus or line to inspect.
          </p>
        </div>

        <div className="flex items-center gap-1.5 self-start sm:self-auto">
          {(["voltage", "loading", "violations"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => setOverlay(mode)}
              className={`px-3 py-1.5 rounded-[6px] text-[12px] font-medium border capitalize ${
                overlay === mode
                  ? "bg-primary-30 text-clean-white border-primary-30"
                  : "bg-clean-white text-deep-graphite border-neutral-border hover:bg-cool-mist"
              }`}
            >
              {mode}
            </button>
          ))}
        </div>
      </div>

      {/* Power-Flow Summary KPIs */}
      <section className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Power Flow
          </div>
          <div className="font-mono text-[18px] font-medium text-deep-graphite">
            {grid?.converged ? "CONVERGED" : "NOT SOLVED"}
          </div>
          <div className="text-[11px] font-mono text-muted-grey truncate">
            {grid?.provenance ?? "advance 1 tick"}
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Substation Import
          </div>
          <div className="font-mono text-[18px] font-medium text-deep-graphite">
            {grid?.converged ? `${grid.ext_grid_import_mw.toFixed(3)} MW` : "—"}
          </div>
          <div className="text-[11px] font-mono text-muted-grey">
            Losses: {grid?.converged ? `${(grid.total_losses_mw * 1000).toFixed(1)} kW` : "—"}
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Voltage Envelope
          </div>
          <div className="font-mono text-[18px] font-medium text-deep-graphite">
            {grid?.converged
              ? `${grid.min_voltage_pu.toFixed(3)}–${grid.max_voltage_pu.toFixed(3)} pu`
              : "—"}
          </div>
          <div className="text-[11px] font-mono text-muted-grey">
            Limit: 0.950–1.050 pu
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Max Line Loading
          </div>
          <div className="font-mono text-[18px] font-medium text-deep-graphite">
            {grid?.converged ? `${grid.max_line_loading_pct.toFixed(1)}%` : "—"}
          </div>
          <div className="text-[11px] font-mono text-muted-grey">
            Thermal limit: 100%
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Violations
          </div>
          <div className="font-mono text-[18px] font-medium text-deep-graphite">
            {grid?.converged
              ? grid.voltage_violations.length + grid.thermal_violations.length
              : "—"}
          </div>
          <div className="text-[11px] font-mono text-muted-grey">
            V: {grid?.voltage_violations.length ?? 0} · T:{" "}
            {grid?.thermal_violations.length ?? 0}
          </div>
        </div>
      </section>

      {/* Interactive Radial Schematic + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-clean-white border border-neutral-border rounded-[8px] p-4 overflow-x-auto">
          {!grid?.converged ? (
            <div className="h-64 flex items-center justify-center text-[13px] font-mono text-muted-grey">
              Step or start the simulation to compute IEEE 33-bus AC power flow.
            </div>
          ) : (
            <svg
              viewBox="0 0 1020 265"
              className="w-full min-w-[720px] h-64"
              role="img"
              aria-label="IEEE 33-bus engineering schematic"
            >
              {/* Lines */}
              {grid.lines.map((line) => {
                const p1 = BUS_COORDS[line.from_bus];
                const p2 = BUS_COORDS[line.to_bus];
                if (!p1 || !p2) return null;
                const stroke =
                  overlay === "loading" || overlay === "violations"
                    ? statusColor(line.status)
                    : "#7899B5";
                const isSel = selectedLine?.line_id === line.line_id;
                return (
                  <line
                    key={line.line_id}
                    x1={p1.x}
                    y1={p1.y}
                    x2={p2.x}
                    y2={p2.y}
                    stroke={isSel ? "#284A63" : stroke}
                    strokeWidth={isSel ? 4 : 2.2}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedLine(line);
                      setSelectedBus(null);
                    }}
                  />
                );
              })}

              {/* Buses */}
              {Array.from(busMap.values()).map((bus) => {
                const pt = BUS_COORDS[bus.bus_id];
                if (!pt) return null;
                const fill =
                  overlay === "voltage" || overlay === "violations"
                    ? statusColor(bus.status)
                    : "#26323A";
                const isSel = selectedBus?.bus_id === bus.bus_id;
                const isZoneLinked =
                  selectedZoneId !== null && bus.zone_id === selectedZoneId;
                return (
                  <g
                    key={bus.bus_id}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedBus(bus);
                      setSelectedLine(null);
                      if (bus.zone_id) setSelectedZoneId(bus.zone_id);
                    }}
                  >
                    {isZoneLinked && (
                      <circle
                        cx={pt.x}
                        cy={pt.y}
                        r={12}
                        fill="none"
                        stroke="#284A63"
                        strokeWidth={1.5}
                        strokeDasharray="3 2"
                      />
                    )}
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isSel ? 9 : bus.bus_id === 0 ? 8 : 6}
                      fill={fill}
                      stroke={isSel || isZoneLinked ? "#284A63" : "#FFFFFF"}
                      strokeWidth={2}
                    />
                    <text
                      x={pt.x}
                      y={pt.y - 11}
                      textAnchor="middle"
                      fontSize="9"
                      fontFamily="IBM Plex Mono, monospace"
                      fill="#546069"
                    >
                      {bus.bus_id}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>

        {/* Inspector Panel */}
        <div className="lg:col-span-4 bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-4">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey border-b border-neutral-border pb-2">
            Component Inspector
          </div>

          {selectedBus ? (
            <div className="space-y-2.5 text-[13px] font-mono">
              <div className="font-sans text-[16px] font-medium text-deep-graphite">
                {selectedBus.name} ({selectedBus.zone_type})
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Voltage</span>
                <span>{selectedBus.vm_pu.toFixed(4)} p.u.</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Angle</span>
                <span>{selectedBus.va_degree.toFixed(3)} deg</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Nominal</span>
                <span>{selectedBus.vn_kv.toFixed(2)} kV</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Net Active Power</span>
                <span>{selectedBus.p_mw.toFixed(4)} MW</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Status</span>
                <span className="uppercase">{selectedBus.status}</span>
              </div>
              {selectedBus.zone_id && (
                <div className="pt-2 border-t border-neutral-border text-[11px] text-muted-grey break-all">
                  ZONE ID: {selectedBus.zone_id}
                </div>
              )}
            </div>
          ) : selectedLine ? (
            <div className="space-y-2.5 text-[13px] font-mono">
              <div className="font-sans text-[16px] font-medium text-deep-graphite">
                Line {selectedLine.line_id} (Bus {selectedLine.from_bus} → Bus{" "}
                {selectedLine.to_bus})
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Thermal Loading</span>
                <span>{selectedLine.loading_percent.toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Power Flow</span>
                <span>{selectedLine.p_from_mw.toFixed(4)} MW</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Line Losses</span>
                <span>{(selectedLine.pl_mw * 1000).toFixed(2)} kW</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Status</span>
                <span className="uppercase">{selectedLine.status}</span>
              </div>
            </div>
          ) : (
            <p className="text-[13px] text-muted-grey">
              Select any bus or line on the IEEE 33-bus schematic to inspect
              calculated power-flow values and zone bindings.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
