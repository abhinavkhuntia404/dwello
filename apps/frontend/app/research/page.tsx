"use client";

import React, { useEffect, useState } from "react";
import { Download, Play } from "lucide-react";
import {
  getExperimentExportUrl,
  listExperiments,
  runControllerComparison,
  type ExperimentComparison,
} from "@/services/api";

export default function ResearchPage() {
  const [experiments, setExperiments] = useState<ExperimentComparison[]>([]);
  const [activeExp, setActiveExp] = useState<ExperimentComparison | null>(null);
  const [name, setName] = useState("Grid Stress Test: Heatwave + Solar Drop + EV Surge");
  const [seed, setSeed] = useState(20261127);
  const [duration, setDuration] = useState(30);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    void listExperiments()
      .then((list) => {
        setExperiments(list);
        if (list.length > 0) setActiveExp(list[0]);
      })
      .catch(() => {});
  }, []);

  const handleRun = async () => {
    setRunning(true);
    try {
      const exp = await runControllerComparison({
        name,
        seed,
        duration_ticks: duration,
        scenario_name: "heatwave_solar_drop_ev_surge",
      });
      setActiveExp(exp);
      setExperiments((prev) => [exp, ...prev]);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Reproducible Controller Benchmarks · Identical Seed & Disturbances
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Research Lab & Grid Stress Test
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Compare Baseline, Centralized, and DWELLO Multi-Agent controllers
          under identical seeds and simultaneous disturbances (heatwave, 40%
          solar drop, 60% EV surge).
        </p>
      </div>

      {/* Stress Test Runner */}
      <section className="bg-clean-white border border-neutral-border rounded-[8px] p-5 flex flex-col lg:flex-row lg:items-end gap-4">
        <div className="flex-1 space-y-1">
          <label className="block text-[12px] font-medium">Experiment Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px]"
          />
        </div>
        <div className="w-full lg:w-36 space-y-1">
          <label className="block text-[12px] font-medium">Seed</label>
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value))}
            className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px] font-mono"
          />
        </div>
        <div className="w-full lg:w-36 space-y-1">
          <label className="block text-[12px] font-medium">Duration (ticks)</label>
          <input
            type="number"
            min={5}
            max={600}
            value={duration}
            onChange={(e) => setDuration(Number(e.target.value))}
            className="w-full rounded-[6px] border border-neutral-border bg-warm-ivory px-3 py-2 text-[13px] font-mono"
          />
        </div>
        <button
          type="button"
          disabled={running}
          onClick={() => void handleRun()}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-[6px] bg-primary-30 text-clean-white text-[13px] font-medium hover:bg-primary-40 disabled:opacity-50"
        >
          <Play className="w-3.5 h-3.5" />
          <span>{running ? "Running 3 Controllers..." : "Run Grid Stress Test"}</span>
        </button>
      </section>

      {/* Active Comparison Results */}
      {activeExp && (
        <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
          <div className="px-5 py-3.5 border-b border-neutral-border flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-medium text-deep-graphite">
                {activeExp.name}
              </h2>
              <div className="text-[11px] font-mono text-muted-grey">
                SEED {activeExp.seed} · {activeExp.duration_ticks} TICKS · ID{" "}
                {activeExp.experiment_id.slice(0, 8)}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <a
                href={getExperimentExportUrl(activeExp.experiment_id, "csv")}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] border border-neutral-border text-[12px] hover:bg-cool-mist"
              >
                <Download className="w-3.5 h-3.5" />
                <span>CSV</span>
              </a>
              <a
                href={getExperimentExportUrl(activeExp.experiment_id, "json")}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] border border-neutral-border text-[12px] hover:bg-cool-mist"
              >
                <Download className="w-3.5 h-3.5" />
                <span>JSON</span>
              </a>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-cool-mist/70 border-b border-neutral-border text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
                <tr>
                  <th className="px-5 py-2.5">Controller</th>
                  <th className="px-5 py-2.5 text-right">Peak (kW)</th>
                  <th className="px-5 py-2.5 text-right">Cost ($)</th>
                  <th className="px-5 py-2.5 text-right">Losses (kWh)</th>
                  <th className="px-5 py-2.5 text-right">V Viol.</th>
                  <th className="px-5 py-2.5 text-right">MAE (kW)</th>
                  <th className="px-5 py-2.5 text-right">Rejected / FB</th>
                  <th className="px-5 py-2.5 text-right">Runtime (ms)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-border font-mono">
                {Object.values(activeExp.controllers).map((c) => (
                  <tr key={c.controller_type}>
                    <td className="px-5 py-3 font-sans font-medium uppercase">
                      {c.controller_type}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.peak_demand_kw.toFixed(1)}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.energy_cost_usd.toFixed(3)}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.total_losses_kwh.toFixed(3)}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.voltage_violations}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.mae_kw.toFixed(1)}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.rejected_proposals} / {c.fallback_activations}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {c.runtime_ms.toFixed(1)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {experiments.length > 1 && (
        <section className="text-[12px] font-mono text-muted-grey">
          Saved experiments in session: {experiments.length}
        </section>
      )}
    </div>
  );
}
