"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  approveAutomationDecision,
  fetchAutomationDecisions,
  fetchAutomationStatus,
  updateAutomationMode,
  type AutomationStatus,
  type ControlDecisionItem,
  type SimulationState,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

const MODES: Array<{ value: SimulationState["operating_mode"]; label: string }> = [
  { value: "AUTONOMOUS", label: "Autonomous" },
  { value: "MANUAL", label: "Manual Approval" },
  { value: "OBSERVE_ONLY", label: "Observe Only" },
  { value: "EMERGENCY_SIMULATION", label: "Emergency Simulation" },
];

const CONTROLLERS: Array<{
  value: AutomationStatus["controller_type"];
  label: string;
}> = [
  { value: "baseline", label: "Baseline (No Opt)" },
  { value: "centralized", label: "Centralized" },
  { value: "multi_agent", label: "DWELLO Multi-Agent" },
];

export default function AutomationPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const [status, setStatus] = useState<AutomationStatus | null>(null);
  const [decisions, setDecisions] = useState<ControlDecisionItem[]>([]);
  const [selected, setSelected] = useState<ControlDecisionItem | null>(null);

  const load = useCallback(async () => {
    if (!simulation?.id) return;
    try {
      const [s, d] = await Promise.all([
        fetchAutomationStatus(simulation.id),
        fetchAutomationDecisions(simulation.id),
      ]);
      setStatus(s);
      setDecisions(d);
      if (!selected && d.length > 0) setSelected(d[0]);
    } catch {
      // Ignore transient errors
    }
  }, [simulation?.id, selected]);

  useEffect(() => {
    void load();
  }, [load, simulation?.tick]);

  const handleModeChange = async (
    mode: SimulationState["operating_mode"]
  ) => {
    if (!simulation?.id) return;
    const updated = await updateAutomationMode(simulation.id, {
      operating_mode: mode,
    });
    setStatus(updated);
  };

  const handleControllerChange = async (
    controller: AutomationStatus["controller_type"]
  ) => {
    if (!simulation?.id) return;
    const updated = await updateAutomationMode(simulation.id, {
      controller_type: controller,
    });
    setStatus(updated);
  };

  const handleApprove = async (decisionId: string) => {
    if (!simulation?.id) return;
    await approveAutomationDecision(simulation.id, decisionId);
    await load();
  };

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Optimization, AC Power-Flow Validation & Decision Explainability
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Autonomous Operations
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Every candidate schedule is validated against IEEE 33-bus voltage and
          thermal constraints before simulated execution. Rejected schedules
          trigger the validated fallback controller.
        </p>
      </div>

      {/* Mode & Controller Controls */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-6 bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-3">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Grid Operating Mode
          </div>
          <div className="grid grid-cols-2 gap-2">
            {MODES.map((m) => (
              <button
                key={m.value}
                type="button"
                disabled={!simulation}
                onClick={() => void handleModeChange(m.value)}
                className={`px-3 py-2 rounded-[6px] text-[12px] font-medium border text-left ${
                  status?.operating_mode === m.value
                    ? "bg-primary-30 text-clean-white border-primary-30"
                    : "bg-cool-mist/50 text-deep-graphite border-neutral-border hover:bg-cool-mist"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-6 bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-3">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Active Controller & Audit Counters
          </div>
          <div className="grid grid-cols-3 gap-2">
            {CONTROLLERS.map((c) => (
              <button
                key={c.value}
                type="button"
                disabled={!simulation}
                onClick={() => void handleControllerChange(c.value)}
                className={`px-2.5 py-2 rounded-[6px] text-[12px] font-medium border text-left ${
                  status?.controller_type === c.value
                    ? "bg-primary-30 text-clean-white border-primary-30"
                    : "bg-cool-mist/50 text-deep-graphite border-neutral-border hover:bg-cool-mist"
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-4 gap-2 pt-2 border-t border-neutral-border text-[11px] font-mono">
            <div>
              ACCEPTED: <strong>{status?.accepted_count ?? 0}</strong>
            </div>
            <div>
              REJECTED: <strong>{status?.rejected_count ?? 0}</strong>
            </div>
            <div>
              FALLBACKS: <strong>{status?.fallback_count ?? 0}</strong>
            </div>
            <div>
              PENDING: <strong>{status?.pending_approval_count ?? 0}</strong>
            </div>
          </div>
        </div>
      </section>

      {/* Decision History + Explainability Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
          <div className="px-5 py-3.5 border-b border-neutral-border flex items-center justify-between">
            <h2 className="text-[15px] font-medium text-deep-graphite">
              Control Decision Audit Log ({decisions.length})
            </h2>
            <span className="text-[11px] font-mono text-muted-grey">
              SIMULATION-ONLY
            </span>
          </div>
          <div className="divide-y divide-neutral-border max-h-[420px] overflow-y-auto">
            {decisions.map((d) => (
              <div
                key={d.decision_id}
                onClick={() => setSelected(d)}
                className={`px-5 py-3 cursor-pointer hover:bg-warm-ivory/60 flex items-center justify-between gap-3 text-[12px] ${
                  selected?.decision_id === d.decision_id ? "bg-primary-95/40" : ""
                }`}
              >
                <div className="space-y-0.5 font-mono">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-deep-graphite">
                      TICK {d.tick}
                    </span>
                    <span className="text-muted-grey">{d.controller_type}</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] border bg-cool-mist border-neutral-border uppercase">
                      {d.validation_status}
                    </span>
                  </div>
                  <div className="text-[11px] text-muted-grey">
                    Obj {d.objective_value.toFixed(3)} · Solver{" "}
                    {d.proposal.solver_used ?? "none"}
                  </div>
                </div>

                {d.validation_status === "pending_approval" && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void handleApprove(d.decision_id);
                    }}
                    className="px-2.5 py-1 rounded-[6px] bg-primary-30 text-clean-white text-[11px] font-medium"
                  >
                    Approve
                  </button>
                )}
              </div>
            ))}
            {decisions.length === 0 && (
              <div className="px-5 py-10 text-center text-[13px] text-muted-grey">
                Step or run the simulation to inspect control decisions.
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-5 bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-4">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey border-b border-neutral-border pb-2">
            Decision Explainability Record
          </div>
          {selected ? (
            <div className="space-y-3 text-[12px] font-mono">
              <div className="flex justify-between">
                <span className="text-muted-grey">Validation Status</span>
                <strong className="uppercase">{selected.validation_status}</strong>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Operating Mode</span>
                <span>{selected.operating_mode}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Fallback Activated</span>
                <span>{selected.fallback_used ? "YES" : "NO"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Before / After V_min</span>
                <span>
                  {selected.before_state.min_voltage_pu?.toFixed(4)} →{" "}
                  {selected.after_state.min_voltage_pu?.toFixed(4)} pu
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Before / After Violations</span>
                <span>
                  {selected.before_state.violations ?? 0} →{" "}
                  {selected.after_state.violations ?? 0}
                </span>
              </div>
              {selected.rejection_reason && (
                <div className="p-2.5 rounded bg-error-95 text-error-40">
                  REJECTED: {selected.rejection_reason}
                </div>
              )}
              <div className="pt-2 border-t border-neutral-border">
                <div className="text-[11px] text-muted-grey mb-1">
                  CONSTRAINTS CHECKED
                </div>
                <div className="text-[11px] text-deep-graphite">
                  {selected.constraints_checked.join(", ")}
                </div>
              </div>
              <div className="pt-2 border-t border-neutral-border">
                <div className="text-[11px] text-muted-grey mb-1">
                  PROPOSED SETPOINTS
                </div>
                <pre className="text-[11px] bg-cool-mist p-2 rounded overflow-x-auto">
                  {JSON.stringify(selected.proposal, null, 2)}
                </pre>
              </div>
            </div>
          ) : (
            <p className="text-[13px] text-muted-grey">
              Select a decision record to inspect its triggering observation,
              constraints checked, and before/after grid state.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
