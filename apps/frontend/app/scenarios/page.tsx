"use client";

import React, { useState } from "react";
import { useSimulationStore } from "@/stores/simulationStore";
import type { SimulationState } from "@/services/api";

const EVENT_TYPES = [
  { value: "demand_spike", label: "Demand Spike" },
  { value: "ev_surge", label: "EV Charging Surge" },
  { value: "temperature_increase", label: "Temperature Increase" },
  { value: "cloud_cover", label: "Sudden Cloud Cover" },
  { value: "solar_drop", label: "Solar Generation Drop" },
  { value: "occupancy_change", label: "Occupancy Change" },
];

const OPERATING_MODES: Array<{
  value: SimulationState["operating_mode"];
  label: string;
}> = [
  { value: "AUTONOMOUS", label: "Autonomous" },
  { value: "MANUAL", label: "Manual" },
  { value: "OBSERVE_ONLY", label: "Observe Only" },
  { value: "EMERGENCY_SIMULATION", label: "Emergency Simulation" },
];

export default function ScenariosPage() {
  const {
    simulation,
    events,
    actionPending,
    actionError,
    injectEvent,
    cancelEvent,
    setOperatingMode,
  } = useSimulationStore();

  const [eventType, setEventType] = useState("demand_spike");
  const [zoneId, setZoneId] = useState<string>("citywide");
  const [severityPct, setSeverityPct] = useState<number>(35);
  const [durationTicks, setDurationTicks] = useState<number>(30);
  const [startOffset, setStartOffset] = useState<number>(1);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!simulation) return;
    await injectEvent({
      event_type: eventType,
      affected_zone_id: zoneId === "citywide" ? null : zoneId,
      severity: severityPct / 100,
      start_tick: simulation.tick + Math.max(0, startOffset),
      duration_ticks: durationTicks,
    });
  };

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Event Injection & Disturbance Control · Milestone 2
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Scenario Studio
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Introduce validated disturbances into the running simulation, schedule
          future events, and switch grid operating modes.
        </p>
      </div>

      {actionError && (
        <div className="bg-error-95 border border-muted-red/40 rounded-[6px] px-4 py-3 text-[13px] text-error-40 font-mono">
          {actionError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Event Creation Form */}
        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="lg:col-span-5 bg-clean-white border border-neutral-border rounded-[8px] p-6 space-y-5"
        >
          <div className="flex items-center justify-between border-b border-neutral-border pb-3">
            <h2 className="text-[15px] font-medium text-deep-graphite">
              Introduce Disturbance
            </h2>
            <span className="text-[11px] font-mono text-muted-grey">
              CURRENT TICK: {simulation?.tick ?? 0}
            </span>
          </div>

          <div className="space-y-1.5">
            <label className="block text-[12px] font-medium text-deep-graphite">
              Event Type
            </label>
            <select
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
              className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px]"
            >
              {EVENT_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block text-[12px] font-medium text-deep-graphite">
              Affected Zone
            </label>
            <select
              value={zoneId}
              onChange={(e) => setZoneId(e.target.value)}
              className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px]"
            >
              <option value="citywide">Citywide (All Zones)</option>
              {(simulation?.zones ?? []).map((z) => (
                <option key={z.id} value={z.id}>
                  {z.name} ({z.zone_type})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <div className="flex justify-between text-[12px]">
              <span className="font-medium text-deep-graphite">Severity</span>
              <span className="font-mono text-primary-30">{severityPct}%</span>
            </div>
            <input
              type="range"
              min={5}
              max={150}
              step={5}
              value={severityPct}
              onChange={(e) => setSeverityPct(Number(e.target.value))}
              className="w-full"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label className="block text-[12px] font-medium text-deep-graphite">
                Duration (ticks)
              </label>
              <input
                type="number"
                min={1}
                max={3600}
                value={durationTicks}
                onChange={(e) => setDurationTicks(Number(e.target.value))}
                className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px] font-mono"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-[12px] font-medium text-deep-graphite">
                Start Delay (ticks)
              </label>
              <input
                type="number"
                min={0}
                max={3600}
                value={startOffset}
                onChange={(e) => setStartOffset(Number(e.target.value))}
                className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px] font-mono"
              />
            </div>
          </div>

          <div className="space-y-1.5 pt-2 border-t border-neutral-border">
            <label className="block text-[12px] font-medium text-deep-graphite">
              Grid Operating Mode
            </label>
            <div className="grid grid-cols-2 gap-2">
              {OPERATING_MODES.map((m) => {
                const active = simulation?.operating_mode === m.value;
                return (
                  <button
                    key={m.value}
                    type="button"
                    disabled={!simulation}
                    onClick={() => void setOperatingMode(m.value)}
                    className={`px-2.5 py-1.5 rounded-[6px] text-[12px] font-medium border text-left transition-colors ${
                      active
                        ? "bg-primary-30 text-clean-white border-primary-30"
                        : "bg-cool-mist/50 text-deep-graphite border-neutral-border hover:bg-cool-mist"
                    }`}
                  >
                    {m.label}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="submit"
            disabled={!simulation || actionPending}
            className="w-full py-2.5 rounded-[6px] bg-primary-30 text-clean-white text-[13px] font-medium hover:bg-primary-40 transition-colors disabled:opacity-50"
          >
            Inject Simulation Event
          </button>
        </form>

        {/* Event Log / Queue */}
        <div className="lg:col-span-7 bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden flex flex-col">
          <div className="px-5 py-3.5 border-b border-neutral-border flex items-center justify-between">
            <h2 className="text-[15px] font-medium text-deep-graphite">
              Simulation Event Queue ({events.length})
            </h2>
            <span className="text-[11px] font-mono text-muted-grey">
              BACKEND VALIDATED
            </span>
          </div>

          <div className="divide-y divide-neutral-border flex-1">
            {events.map((ev) => {
              const zoneName = ev.affected_zone_id
                ? simulation?.zones.find((z) => z.id === ev.affected_zone_id)
                    ?.name ?? "Zone"
                : "Citywide";
              return (
                <div
                  key={ev.id}
                  className="px-5 py-3.5 flex items-center justify-between gap-4 text-[13px]"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-deep-graphite">
                        {ev.event_type}
                      </span>
                      <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-cool-mist border border-neutral-border uppercase">
                        {ev.status}
                      </span>
                    </div>
                    <div className="font-mono text-[12px] text-muted-grey">
                      {zoneName} · Severity {(ev.severity * 100).toFixed(0)}% ·
                      Ticks {ev.start_tick}→{ev.end_tick}
                    </div>
                  </div>
                  {(ev.status === "scheduled" || ev.status === "active") && (
                    <button
                      type="button"
                      onClick={() => void cancelEvent(ev.id)}
                      className="px-2.5 py-1 rounded-[6px] border border-neutral-border text-[12px] text-error-40 hover:bg-error-95"
                    >
                      Cancel
                    </button>
                  )}
                </div>
              );
            })}
            {events.length === 0 && (
              <div className="px-5 py-12 text-center text-[13px] text-muted-grey">
                No events injected yet. Use the Scenario Studio form to
                introduce a disturbance.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
