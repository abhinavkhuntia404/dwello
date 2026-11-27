"use client";

import React, { useEffect, useState } from "react";
import {
  fetchAgentMessages,
  fetchAgentsStatus,
  fetchForecasts,
  type AgentMessageItem,
  type AgentStatusItem,
  type ForecastSnapshot,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

export default function AgentsPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const [agents, setAgents] = useState<AgentStatusItem[]>([]);
  const [messages, setMessages] = useState<AgentMessageItem[]>([]);
  const [forecasts, setForecasts] = useState<ForecastSnapshot | null>(null);
  const [senderFilter, setSenderFilter] = useState<string>("");

  useEffect(() => {
    if (!simulation?.id) return;
    let active = true;
    void Promise.all([
      fetchAgentsStatus(simulation.id),
      fetchAgentMessages(simulation.id, senderFilter || undefined),
      fetchForecasts(simulation.id),
    ])
      .then(([a, m, f]) => {
        if (!active) return;
        setAgents(a);
        setMessages(m);
        setForecasts(f);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [simulation?.id, simulation?.tick, senderFilter]);

  return (
    <div className="space-y-8">
      <div className="border-b border-neutral-border pb-5">
        <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
          Structured Multi-Agent Coordination · 300s Forecast Horizon
        </div>
        <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
          Multi-Agent Intelligence
        </h1>
        <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
          Specialized agents communicating via strictly typed JSON envelopes.
          Confidence scores are calibrated from Digital Twin residuals and
          meteorological uncertainty.
        </p>
      </div>

      {/* 9-Agent Roster */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {agents.map((ag) => (
          <div
            key={ag.agent_id}
            className="bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-2"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[13px] font-medium text-deep-graphite">
                {ag.agent_id}
              </span>
              <span
                className={`font-mono text-[10px] px-2 py-0.5 rounded-full border uppercase ${
                  ag.status === "failed"
                    ? "bg-error-95 text-error-40 border-muted-red"
                    : "bg-secondary-95 text-secondary-30 border-sage-green"
                }`}
              >
                {ag.status}
              </span>
            </div>
            <p className="text-[12px] text-muted-grey">{ag.role}</p>
            <div className="flex items-center justify-between text-[11px] font-mono pt-1 border-t border-neutral-border">
              <span>
                CONF:{" "}
                <strong>
                  {ag.last_confidence !== null
                    ? `${(ag.last_confidence * 100).toFixed(1)}%`
                    : "—"}
                </strong>
              </span>
              <span>MSGS: {ag.messages_sent}</span>
              <span>FAIL: {ag.failure_count}</span>
            </div>
          </div>
        ))}
      </section>

      {/* Calibrated Forecasts */}
      <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
        <div className="px-5 py-3.5 border-b border-neutral-border flex items-center justify-between">
          <h2 className="text-[15px] font-medium text-deep-graphite">
            Short-Term Zone Demand & Solar Forecasts (+300s)
          </h2>
          <span className="text-[11px] font-mono text-muted-grey">
            SOLAR FORECAST: {forecasts?.solar_forecast_kw.toFixed(1) ?? "0.0"} kW
            (CONF{" "}
            {forecasts?.solar_confidence
              ? `${(forecasts.solar_confidence * 100).toFixed(0)}%`
              : "—"}
            )
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="bg-cool-mist/70 border-b border-neutral-border text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              <tr>
                <th className="px-5 py-2.5">Zone</th>
                <th className="px-5 py-2.5 text-right">Predicted Demand</th>
                <th className="px-5 py-2.5 text-right">95% Uncertainty</th>
                <th className="px-5 py-2.5 text-right">Calibrated Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-border font-mono">
              {(forecasts?.zones ?? []).map((z) => (
                <tr key={z.zone_id}>
                  <td className="px-5 py-2.5 font-sans font-medium">
                    {z.zone_name}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {z.predicted_demand_kw.toFixed(1)} kW
                  </td>
                  <td className="px-5 py-2.5 text-right text-muted-grey">
                    ±{z.uncertainty_95_kw.toFixed(1)} kW
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {(z.confidence * 100).toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Structured Message Log */}
      <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
        <div className="px-5 py-3.5 border-b border-neutral-border flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-[15px] font-medium text-deep-graphite">
            Structured Agent Message Bus ({messages.length})
          </h2>
          <select
            value={senderFilter}
            onChange={(e) => setSenderFilter(e.target.value)}
            className="rounded-[6px] border border-neutral-border bg-warm-ivory px-2.5 py-1 text-[12px] font-mono"
            aria-label="Filter messages by sender"
          >
            <option value="">All Senders</option>
            {agents.map((a) => (
              <option key={a.agent_id} value={a.agent_id}>
                {a.agent_id}
              </option>
            ))}
          </select>
        </div>

        <div className="divide-y divide-neutral-border max-h-96 overflow-y-auto">
          {messages.slice(0, 40).map((m) => (
            <div key={m.message_id} className="px-5 py-3 text-[12px] font-mono space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-primary-30 font-medium">{m.sender}</span>
                  <span className="text-muted-grey"> → </span>
                  <span className="text-deep-graphite">{m.recipient}</span>
                </div>
                <div className="flex items-center gap-2 text-[11px] text-muted-grey">
                  <span className="px-1.5 py-0.5 rounded bg-cool-mist border border-neutral-border uppercase">
                    {m.message_type}
                  </span>
                  <span>TICK {m.tick}</span>
                </div>
              </div>
              <div className="text-[11px] text-muted-grey break-all">
                {JSON.stringify(m.payload)}
              </div>
            </div>
          ))}
          {messages.length === 0 && (
            <div className="px-5 py-8 text-center text-[13px] text-muted-grey font-sans">
              Step or start the simulation to observe structured agent messages.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
