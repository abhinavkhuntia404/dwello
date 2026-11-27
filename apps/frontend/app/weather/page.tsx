"use client";

import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  fetchWeatherForecast,
  refreshWeather,
  type WeatherForecast,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

export default function WeatherPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const [forecast, setForecast] = useState<WeatherForecast | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async (forceRefresh = false) => {
    setLoading(true);
    setError(null);
    try {
      const data = forceRefresh
        ? await refreshWeather()
        : await fetchWeatherForecast();
      setForecast(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load weather");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load(false);
  }, []);

  const current = simulation?.current_weather;

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-border pb-5">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Meteorological Integration · Bengaluru Reference (12.9716° N,
            77.5946° E)
          </div>
          <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
            Weather & Solar Irradiance
          </h1>
          <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
            Cached external weather (Open-Meteo) with deterministic fallback.
            Synthetic weather disturbances are applied separately in simulation
            time.
          </p>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={() => void load(true)}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-[6px] bg-primary-30 text-clean-white text-[13px] font-medium hover:bg-primary-40 disabled:opacity-50 self-start sm:self-auto"
        >
          <RefreshCw
            className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`}
          />
          <span>Refresh Cache</span>
        </button>
      </div>

      {error && (
        <div className="bg-error-95 border border-muted-red/40 rounded-[6px] px-4 py-3 text-[13px] text-error-40 font-mono">
          {error}
        </div>
      )}

      {/* Active Interpolated Simulation Weather */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Ambient Temperature
          </div>
          <div className="font-mono text-[24px] font-medium text-deep-graphite">
            {current ? `${current.temperature_c.toFixed(1)} °C` : "—"}
          </div>
          <div className="text-[12px] font-mono text-muted-grey">
            Humidity: {current ? `${current.humidity_percent.toFixed(0)}%` : "—"}
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Shortwave Radiation
          </div>
          <div className="font-mono text-[24px] font-medium text-deep-graphite">
            {current
              ? `${current.shortwave_radiation_wm2.toFixed(0)} W/m²`
              : "—"}
          </div>
          <div className="text-[12px] font-mono text-muted-grey">
            Cloud cover:{" "}
            {current ? `${current.cloud_cover_percent.toFixed(0)}%` : "—"}
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Wind & Precipitation
          </div>
          <div className="font-mono text-[24px] font-medium text-deep-graphite">
            {current ? `${current.wind_speed_ms.toFixed(1)} m/s` : "—"}
          </div>
          <div className="text-[12px] font-mono text-muted-grey">
            Precip: {current ? `${current.precipitation_mm.toFixed(1)} mm` : "—"}
          </div>
        </div>

        <div className="bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-1">
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Provenance & Source
          </div>
          <div className="font-mono text-[16px] font-medium text-deep-graphite uppercase">
            {current?.source ?? forecast?.provider_name ?? "—"}
          </div>
          <div className="text-[12px] font-mono text-muted-grey uppercase">
            {current?.provenance ?? "AWAITING TICK"}
          </div>
        </div>
      </section>

      {/* Hourly Forecast / Fallback Table */}
      <section className="bg-clean-white border border-neutral-border rounded-[8px] overflow-hidden">
        <div className="px-5 py-3.5 border-b border-neutral-border flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-[15px] font-medium text-deep-graphite">
            Cached Hourly Meteorological Series (24h)
          </h2>
          <span className="text-[11px] font-mono text-muted-grey">
            {forecast
              ? `RETRIEVED ${new Date(forecast.retrieved_at_utc).toISOString()} · ${forecast.attribution}`
              : "LOADING"}
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="bg-cool-mist/70 border-b border-neutral-border text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              <tr>
                <th className="px-5 py-2.5">Timestamp (UTC)</th>
                <th className="px-5 py-2.5 text-right">Temp (°C)</th>
                <th className="px-5 py-2.5 text-right">Humidity (%)</th>
                <th className="px-5 py-2.5 text-right">Cloud (%)</th>
                <th className="px-5 py-2.5 text-right">Radiation (W/m²)</th>
                <th className="px-5 py-2.5 text-right">Provenance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-border font-mono">
              {(forecast?.points ?? []).map((pt) => (
                <tr key={pt.timestamp_utc} className="hover:bg-warm-ivory/60">
                  <td className="px-5 py-2.5">
                    {new Date(pt.timestamp_utc).toISOString().slice(0, 16).replace("T", " ")}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {pt.temperature_c.toFixed(1)}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {pt.humidity_percent.toFixed(0)}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {pt.cloud_cover_percent.toFixed(0)}
                  </td>
                  <td className="px-5 py-2.5 text-right">
                    {pt.shortwave_radiation_wm2.toFixed(0)}
                  </td>
                  <td className="px-5 py-2.5 text-right uppercase text-[11px] text-muted-grey">
                    {pt.source} / {pt.provenance}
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
