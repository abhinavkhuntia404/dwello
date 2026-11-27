"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  calibrateTwin,
  fetchTwinState,
  fetchTwinVersions,
  rollbackTwin,
  type TwinState,
  type TwinVersionRecord,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

export default function BehaviourPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const [twin, setTwin] = useState<TwinState | null>(null);
  const [versions, setVersions] = useState<TwinVersionRecord[]>([]);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!simulation?.id) return;
    try {
      const [t, v] = await Promise.all([
        fetchTwinState(simulation.id),
        fetchTwinVersions(simulation.id),
      ]);
      setTwin(t);
      setVersions(v);
    } catch {
      // Ignore transient errors
    }
  }, [simulation?.id]);

  useEffect(() => {
    void load();
  }, [load, simulation?.tick]);

  const handleCalibrate = async () => {
    if (!simulation?.id) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await calibrateTwin(simulation.id);
      setFeedback(
        res.approved
          ? `Candidate v${res.version_number} promoted: ${res.reason}`
          : `Candidate v${res.version_number} rejected: ${res.reason}`
      );
      await load();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Calibration failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRollback = async (ver: number) => {
    if (!simulation?.id) return;
    setBusy(true);
    try {
      await rollbackTwin(simulation.id, ver);
      setFeedback(`Rolled back behavioural model to v${ver}`);
      await load();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-border pb-5">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Behavioural Twin · Active Model v{twin?.active_version ?? 1} ·
            Physical Network Immutable
          </div>
          <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
            Behaviour & Drift Calibration
          </h1>
          <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
            Compares observed zone demand against the behavioural digital twin,
            detects persistent drift, and validates candidate recalibrations on
            held-out observations.
          </p>
        </div>

        <button
          type="button"
          disabled={!simulation || busy}
          onClick={() => void handleCalibrate()}
          className="px-4 py-2 rounded-[6px] bg-primary-30 text-clean-white text-[13px] font-medium hover:bg-primary-40 disabled:opacity-50 self-start sm:self-auto"
        >
          {busy ? "Validating..." : "Calibrate Twin (Holdout)"}
        </button>
      </div>

      {feedback && (
        <div className="bg-cool-mist border border-neutral-border rounded-[6px] px-4 py-3 text-[13px] font-mono text-deep-graphite">
          {feedback}
        </div>
      )}

      {/* Per-Zone Drift & Error Metrics */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {(twin?.zones ?? []).map((z) => (
          <div
            key={z.zone_id}
            className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-[15px] font-medium text-deep-graphite">
                {z.zone_name}
              </span>
              <span
                className={`font-mono text-[11px] px-2 py-0.5 rounded-full border ${
                  z.drift_detected
                    ? "bg-warning-95 text-warning-30 border-subdued-amber"
                    : "bg-secondary-95 text-secondary-30 border-sage-green"
                }`}
              >
                {z.drift_detected ? "DRIFT DETECTED" : "CALIBRATED"}
              </span>
            </div>

            <div className="space-y-1 text-[12px] font-mono">
              <div className="flex justify-between">
                <span className="text-muted-grey">Observed / Predicted</span>
                <span>
                  {z.observed_kw.toFixed(1)} / {z.predicted_kw.toFixed(1)} kW
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">MAE / RMSE</span>
                <span>
                  {z.mae_kw.toFixed(1)} / {z.rmse_kw.toFixed(1)} kW
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">95% Uncertainty</span>
                <span>±{z.uncertainty_95_kw.toFixed(1)} kW</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-grey">Scale Factor</span>
                <span>{z.scale_factor.toFixed(4)}×</span>
              </div>
            </div>

            {z.drift_reason && (
              <div className="text-[11px] font-mono text-warning-30 bg-warning-95/60 p-2 rounded">
                {z.drift_reason}
              </div>
            )}
          </div>
        ))}
      </section>

      {/* Model Version History */}
      <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
        <div className="px-5 py-3.5 border-b border-neutral-border flex items-center justify-between">
          <h2 className="text-[15px] font-medium text-deep-graphite">
            Behavioural Model Version History ({versions.length})
          </h2>
          <span className="text-[11px] font-mono text-muted-grey">
            70% TRAIN / 30% CHRONOLOGICAL HOLDOUT
          </span>
        </div>
        <div className="divide-y divide-neutral-border">
          {versions.map((v) => (
            <div
              key={v.version_number}
              className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[13px]"
            >
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-medium">
                    v{v.version_number}
                  </span>
                  <span
                    className={`font-mono text-[11px] px-2 py-0.5 rounded-full border ${
                      v.approved
                        ? "bg-secondary-95 text-secondary-30 border-sage-green"
                        : "bg-error-95 text-error-40 border-muted-red"
                    }`}
                  >
                    {v.approved ? "APPROVED" : "REJECTED"}
                  </span>
                  {v.is_active && (
                    <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-primary-95 text-primary-30 border border-muted-steel-blue">
                      ACTIVE
                    </span>
                  )}
                </div>
                <div className="text-[12px] text-muted-grey">{v.reason}</div>
              </div>

              {v.approved && !v.is_active && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleRollback(v.version_number)}
                  className="px-3 py-1 rounded-[6px] border border-neutral-border text-[12px] hover:bg-cool-mist self-start sm:self-auto"
                >
                  Rollback to v{v.version_number}
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
