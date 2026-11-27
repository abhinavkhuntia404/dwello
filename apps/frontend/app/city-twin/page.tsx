"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import {
  fetchTwinState,
  type TwinAssetLive,
  type TwinState,
} from "@/services/api";
import { useSimulationStore } from "@/stores/simulationStore";

const ZONE_LAYOUT: Record<
  string,
  { cx: number; cy: number; busLabel: string; color: string }
> = {
  residential: {
    cx: 210,
    cy: 155,
    busLabel: "Buses 1–11 (DER Bus 6)",
    color: "#7899B5",
  },
  commercial: {
    cx: 480,
    cy: 115,
    busLabel: "Buses 12–21 (DER Bus 17)",
    color: "#284A63",
  },
  industrial: {
    cx: 740,
    cy: 185,
    busLabel: "Buses 22–32 (DER Bus 25)",
    color: "#546069",
  },
};

export default function CityTwinPage() {
  const simulation = useSimulationStore((s) => s.simulation);
  const selectedZoneId = useSimulationStore((s) => s.selectedZoneId);
  const setSelectedZoneId = useSimulationStore((s) => s.setSelectedZoneId);

  const [twin, setTwin] = useState<TwinState | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<TwinAssetLive | null>(
    null
  );
  const [showWeatherOverlay, setShowWeatherOverlay] = useState(true);

  useEffect(() => {
    if (!simulation?.id) return;
    let active = true;
    void fetchTwinState(simulation.id)
      .then((data) => {
        if (active) setTwin(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [simulation?.id, simulation?.tick]);

  const activeZoneId =
    selectedZoneId ?? simulation?.zones[0]?.id ?? null;
  const activeZone = simulation?.zones.find((z) => z.id === activeZoneId);
  const activeTwinZone = twin?.zones.find((z) => z.zone_id === activeZoneId);
  const zoneAssets = (twin?.assets ?? []).filter(
    (a) => a.zone_id === activeZoneId
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-border pb-4">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
            Graph Digital Twin · Behavioural v{twin?.active_version ?? 1} ·{" "}
            {twin?.physical_model.node_count ?? 0} Nodes /{" "}
            {twin?.physical_model.edge_count ?? 0} Edges
          </div>
          <h1 className="mt-1 text-[24px] sm:text-[34px] font-medium tracking-[-0.6px] text-deep-graphite">
            City Digital Twin
          </h1>
          <p className="mt-1 text-[14px] text-muted-grey max-w-2xl">
            Spatial urban energy twin bound to immutable IEEE 33-bus physical
            identifiers. Select a zone or asset to inspect twin residuals and
            trace its electrical feeder.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowWeatherOverlay((v) => !v)}
          className={`px-3 py-1.5 rounded-[6px] text-[12px] font-medium border self-start sm:self-auto ${
            showWeatherOverlay
              ? "bg-primary-30 text-clean-white border-primary-30"
              : "bg-clean-white text-deep-graphite border-neutral-border"
          }`}
        >
          Weather Overlay: {showWeatherOverlay ? "ON" : "OFF"}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Interactive Isometric Spatial Twin Viewport */}
        <div className="lg:col-span-8 bg-clean-white border border-neutral-border rounded-[8px] p-4 space-y-3">
          {/* Minimal Telemetry HUD */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-3 py-2 bg-cool-mist/70 border border-neutral-border rounded-[6px] text-[12px] font-mono">
            <div>
              <span className="text-muted-grey">DEMAND: </span>
              <strong>
                {simulation ? `${simulation.total_demand_kw.toFixed(0)} kW` : "—"}
              </strong>
            </div>
            <div>
              <span className="text-muted-grey">SOLAR: </span>
              <strong className="text-secondary-30">
                {simulation ? `${simulation.total_solar_kw.toFixed(0)} kW` : "—"}
              </strong>
            </div>
            <div>
              <span className="text-muted-grey">BESS SOC: </span>
              <strong>
                {simulation
                  ? `${(simulation.avg_battery_soc * 100).toFixed(1)}%`
                  : "—"}
              </strong>
            </div>
            <div>
              <span className="text-muted-grey">DRIFT: </span>
              <strong
                className={
                  twin?.any_drift_detected
                    ? "text-subdued-amber"
                    : "text-muted-green"
                }
              >
                {twin?.any_drift_detected ? "DETECTED" : "NOMINAL"}
              </strong>
            </div>
          </div>

          <div className="relative overflow-x-auto">
            <svg
              viewBox="0 0 920 340"
              className="w-full min-w-[640px] h-80 bg-warm-ivory/60 border border-neutral-border rounded-[6px]"
              role="img"
              aria-label="Isometric City Digital Twin"
            >
              {/* Substation Bus 0 */}
              <g>
                <polygon
                  points="75,260 115,240 155,260 115,280"
                  fill="#26323A"
                  stroke="#FFFFFF"
                  strokeWidth="1.5"
                />
                <text
                  x="115"
                  y="296"
                  textAnchor="middle"
                  fontSize="10"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="#26323A"
                >
                  EXT GRID · BUS 0
                </text>
              </g>

              {/* Zone Districts */}
              {(simulation?.zones ?? []).map((zone) => {
                const layout = ZONE_LAYOUT[zone.zone_type] ?? {
                  cx: 450,
                  cy: 160,
                  busLabel: "Feeder",
                  color: "#7899B5",
                };
                const isSelected = zone.id === activeZoneId;
                const zoneSolar = (twin?.assets ?? [])
                  .filter(
                    (a) => a.zone_id === zone.id && a.asset_type === "solar"
                  )
                  .reduce((acc, a) => acc + (a.actual_kw ?? 0), 0);
                const zoneBat = (twin?.assets ?? []).find(
                  (a) => a.zone_id === zone.id && a.asset_type === "battery"
                );
                const tz = twin?.zones.find((t) => t.zone_id === zone.id);

                // Building height scales with real zone demand
                const bHeight = Math.max(
                  24,
                  Math.min(72, (zone.current_demand_kw / zone.max_capacity_kw) * 90)
                );

                return (
                  <g
                    key={zone.id}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedZoneId(zone.id);
                      setSelectedAsset(null);
                    }}
                  >
                    {/* Feeder corridor from Substation */}
                    <line
                      x1={115}
                      y1={260}
                      x2={layout.cx}
                      y2={layout.cy + 20}
                      stroke={isSelected ? "#284A63" : "#7899B5"}
                      strokeWidth={isSelected ? 3 : 1.8}
                      strokeDasharray="6 4"
                    />

                    {/* Isometric Zone Base */}
                    <polygon
                      points={`${layout.cx},${layout.cy - 45} ${layout.cx + 95},${layout.cy} ${layout.cx},${layout.cy + 45} ${layout.cx - 95},${layout.cy}`}
                      fill={isSelected ? "#E6F2FF" : "#FFFFFF"}
                      stroke={
                        tz?.drift_detected
                          ? "#D6A45B"
                          : isSelected
                            ? "#284A63"
                            : "#E2E5E3"
                      }
                      strokeWidth={isSelected ? 2.5 : 1.5}
                    />

                    {/* Isometric Building Massing (Left & Right faces) */}
                    <polygon
                      points={`${layout.cx - 32},${layout.cy + 5} ${layout.cx},${layout.cy + 20} ${layout.cx},${layout.cy + 20 - bHeight} ${layout.cx - 32},${layout.cy + 5 - bHeight}`}
                      fill={layout.color}
                      opacity={0.9}
                    />
                    <polygon
                      points={`${layout.cx},${layout.cy + 20} ${layout.cx + 32},${layout.cy + 5} ${layout.cx + 32},${layout.cy + 5 - bHeight} ${layout.cx},${layout.cy + 20 - bHeight}`}
                      fill={layout.color}
                      opacity={0.7}
                    />
                    {/* Rooftop Solar Cap */}
                    <polygon
                      points={`${layout.cx},${layout.cy - 10 - bHeight} ${layout.cx + 32},${layout.cy + 5 - bHeight} ${layout.cx},${layout.cy + 20 - bHeight} ${layout.cx - 32},${layout.cy + 5 - bHeight}`}
                      fill={zoneSolar > 10 ? "#6D9D80" : "#EFEEE8"}
                      stroke="#FFFFFF"
                      strokeWidth="1"
                    />

                    {/* Zone Label & Live kW */}
                    <text
                      x={layout.cx}
                      y={layout.cy + 62}
                      textAnchor="middle"
                      fontSize="12"
                      fontWeight="600"
                      fill="#26323A"
                    >
                      {zone.name}
                    </text>
                    <text
                      x={layout.cx}
                      y={layout.cy + 77}
                      textAnchor="middle"
                      fontSize="10"
                      fontFamily="IBM Plex Mono, monospace"
                      fill="#546069"
                    >
                      {zone.current_demand_kw.toFixed(0)} kW · PV{" "}
                      {zoneSolar.toFixed(0)} kW · SOC{" "}
                      {zoneBat?.soc !== undefined
                        ? `${(zoneBat.soc * 100).toFixed(0)}%`
                        : "—"}
                    </text>
                  </g>
                );
              })}

              {/* Weather Overlay Badge */}
              {showWeatherOverlay && simulation?.current_weather && (
                <g>
                  <rect
                    x="705"
                    y="14"
                    width="200"
                    height="46"
                    rx="6"
                    fill="#FFFFFF"
                    stroke="#E2E5E3"
                  />
                  <text
                    x="717"
                    y="33"
                    fontSize="11"
                    fontFamily="IBM Plex Mono, monospace"
                    fill="#26323A"
                  >
                    {simulation.current_weather.temperature_c.toFixed(1)}°C ·
                    Cloud {simulation.current_weather.cloud_cover_percent.toFixed(0)}%
                  </text>
                  <text
                    x="717"
                    y="49"
                    fontSize="10"
                    fontFamily="IBM Plex Mono, monospace"
                    fill="#74818A"
                  >
                    Irrad{" "}
                    {simulation.current_weather.shortwave_radiation_wm2.toFixed(
                      0
                    )}{" "}
                    W/m² ({simulation.current_weather.source})
                  </text>
                </g>
              )}
            </svg>
          </div>
        </div>

        {/* Right Twin & Asset Inspector */}
        <div className="lg:col-span-4 bg-clean-white border border-neutral-border rounded-[8px] p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-neutral-border pb-2">
            <span className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
              Twin Entity Inspector
            </span>
            {activeZone && (
              <Link
                href="/grid"
                className="inline-flex items-center gap-1 text-[12px] font-medium text-primary-30 hover:underline"
              >
                <span>Trace in Grid</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            )}
          </div>

          {activeZone ? (
            <div className="space-y-4">
              <div>
                <div className="text-[16px] font-medium text-deep-graphite">
                  {activeZone.name} Zone
                </div>
                <div className="font-mono text-[11px] text-muted-grey break-all">
                  ID: {activeZone.id}
                </div>
                <div className="font-mono text-[11px] text-primary-30 mt-0.5">
                  {ZONE_LAYOUT[activeZone.zone_type]?.busLabel}
                </div>
              </div>

              {/* Twin Observed vs Predicted */}
              <div className="bg-cool-mist/60 border border-neutral-border rounded-[6px] p-3 space-y-1.5 text-[12px] font-mono">
                <div className="flex justify-between">
                  <span className="text-muted-grey">Observed Demand</span>
                  <strong>{activeZone.current_demand_kw.toFixed(1)} kW</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-grey">Twin Predicted</span>
                  <span>
                    {activeTwinZone
                      ? `${activeTwinZone.predicted_kw.toFixed(1)} kW`
                      : "—"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-grey">Residual Error</span>
                  <span>
                    {activeTwinZone
                      ? `${activeTwinZone.residual_kw >= 0 ? "+" : ""}${activeTwinZone.residual_kw.toFixed(1)} kW`
                      : "—"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-grey">RMSE (±95% CI)</span>
                  <span>
                    {activeTwinZone
                      ? `${activeTwinZone.rmse_kw.toFixed(1)} (±${activeTwinZone.uncertainty_95_kw.toFixed(1)}) kW`
                      : "—"}
                  </span>
                </div>
              </div>

              {/* Assets in Zone */}
              <div className="space-y-2">
                <div className="text-[11px] font-mono uppercase tracking-[0.6px] text-muted-grey">
                  Zone DER Assets ({zoneAssets.length})
                </div>
                <div className="divide-y divide-neutral-border border border-neutral-border rounded-[6px]">
                  {zoneAssets.map((asset) => (
                    <button
                      key={asset.id}
                      type="button"
                      onClick={() => setSelectedAsset(asset)}
                      className={`w-full px-3 py-2 text-left text-[12px] flex items-center justify-between hover:bg-warm-ivory ${
                        selectedAsset?.id === asset.id ? "bg-primary-95/50" : ""
                      }`}
                    >
                      <div>
                        <div className="font-medium text-deep-graphite">
                          {asset.name}
                        </div>
                        <div className="font-mono text-[11px] text-muted-grey">
                          {asset.asset_type.toUpperCase()} · Cap{" "}
                          {asset.capacity_kw} kW
                        </div>
                      </div>
                      <span className="font-mono text-[12px] text-deep-graphite">
                        {asset.asset_type === "solar"
                          ? `${(asset.actual_kw ?? 0).toFixed(1)} kW`
                          : asset.asset_type === "battery"
                            ? `${((asset.soc ?? 0) * 100).toFixed(0)}%`
                            : `${(asset.power_kw ?? 0).toFixed(1)} kW`}
                      </span>
                    </button>
                  ))}
                </div>
              </div>

              {selectedAsset && (
                <div className="text-[11px] font-mono text-muted-grey border-t border-neutral-border pt-2 break-all">
                  SELECTED ASSET: {selectedAsset.id} ({selectedAsset.provenance})
                </div>
              )}
            </div>
          ) : (
            <p className="text-[13px] text-muted-grey">
              Step or start the simulation to populate City Twin state.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
