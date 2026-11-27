"use client";

import React, { useEffect, useState } from "react";
import { fetchAssetHealth, type AssetHealthItem } from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

export default function AssetHealthPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const [items, setItems] = useState<AssetHealthItem[]>([]);

  useEffect(() => {
    if (!simulation?.id) return;
    let active = true;
    void fetchAssetHealth(simulation.id)
      .then((data) => {
        if (active) setItems(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [simulation?.id, simulation?.tick]);

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Simulated Degradation & Anomaly Indicators · Model Estimate Only
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Asset Health & Predictive Maintenance
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Simulated asset health scores derived from loading, ambient thermal
          stress, and battery throughput. Health scores are explicitly labelled
          as model estimates.
        </p>
      </div>

      <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="bg-cool-mist/70 border-b border-neutral-border text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              <tr>
                <th className="px-5 py-2.5">Asset</th>
                <th className="px-5 py-2.5">Type</th>
                <th className="px-5 py-2.5 text-right">Loading</th>
                <th className="px-5 py-2.5 text-right">Health Score</th>
                <th className="px-5 py-2.5 text-right">Priority</th>
                <th className="px-5 py-2.5">Indicator Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-border font-mono">
              {items.map((item) => (
                <tr key={item.asset_id} className="hover:bg-warm-ivory/60">
                  <td className="px-5 py-3 font-sans font-medium text-deep-graphite">
                    {item.name}
                  </td>
                  <td className="px-5 py-3 uppercase text-[11px] text-muted-grey">
                    {item.asset_type}
                  </td>
                  <td className="px-5 py-3 text-right">
                    {item.loading_percent.toFixed(1)}%
                  </td>
                  <td className="px-5 py-3 text-right font-medium">
                    {item.health_score.toFixed(1)}
                  </td>
                  <td className="px-5 py-3 text-right uppercase text-[11px]">
                    <span
                      className={`px-2 py-0.5 rounded-full border ${
                        item.maintenance_priority === "high"
                          ? "bg-error-95 text-error-40 border-muted-red"
                          : item.maintenance_priority === "medium"
                            ? "bg-warning-95 text-warning-30 border-subdued-amber"
                            : "bg-secondary-95 text-secondary-30 border-sage-green"
                      }`}
                    >
                      {item.maintenance_priority}
                    </span>
                  </td>
                  <td className="px-5 py-3 font-sans text-[12px] text-muted-grey">
                    {item.explanation} ({item.provenance})
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
