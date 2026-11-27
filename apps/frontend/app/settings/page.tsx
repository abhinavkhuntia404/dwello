"use client";

import React from "react";
import { useSimulationStore } from "@/stores/simulationStore";

export default function SettingsPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const backendHealth = useSimulationStore((s) => s.backendHealth);

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Configuration, Provenance & Safety Boundaries
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Settings & Data Sources
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Active simulation parameters, external data attributions, and
          simulation-only safety guarantees.
        </p>
      </div>

      <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-3 text-[13px] font-mono">
          <div className="text-[11px] uppercase tracking-[0.6px] text-muted-grey border-b border-neutral-border pb-2">
            Simulation Parameters
          </div>
          <div className="flex justify-between">
            <span className="text-muted-grey">Simulation ID</span>
            <span>{simulation?.id.slice(0, 12) ?? "—"}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-grey">Master Seed</span>
            <span>{simulation?.seed ?? 20261127}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-grey">Tick Duration</span>
            <span>{simulation?.tick_duration_ms ?? 1000} ms</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-grey">Operating Mode</span>
            <span>{simulation?.operating_mode ?? "OBSERVE_ONLY"}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-grey">Backend Version</span>
            <span>{backendHealth?.version ?? "0.1.0"}</span>
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-3 text-[13px]">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey border-b border-neutral-border pb-2">
            Data Provenance & Attribution
          </div>
          <ul className="space-y-2 text-muted-grey">
            <li>
              <strong className="text-deep-graphite">Weather:</strong>{" "}
              Open-Meteo (CC BY 4.0) for Bengaluru reference coordinates
              (12.9716° N, 77.5946° E), with deterministic diurnal fallback.
            </li>
            <li>
              <strong className="text-deep-graphite">Network Benchmark:</strong>{" "}
              IEEE 33-bus radial distribution feeder (Baran &amp; Wu 1989 /
              pandapower case33bw). Not a claim of real Bengaluru utility
              topology.
            </li>
            <li>
              <strong className="text-deep-graphite">Safety Boundary:</strong>{" "}
              Simulation-only. No live SCADA, switching, or hardware actuation.
            </li>
          </ul>
        </div>
      </section>
    </div>
  );
}
