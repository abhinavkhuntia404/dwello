from __future__ import annotations

from typing import Any

from app.simulation.manager import SimulationRuntime


def compute_asset_health(rt: SimulationRuntime) -> list[dict[str, Any]]:
    """
    Compute simulated predictive maintenance and health indicators for all assets.
    All health scores and failure probabilities are explicitly labelled as model estimates.
    """
    ambient_c = rt.current_weather.temperature_c if rt.current_weather else 25.0
    ticks = max(1, rt.clock.tick)
    operating_hours = round((ticks * rt.clock.tick_duration_ms) / 3_600_000.0, 4)

    items: list[dict[str, Any]] = []
    for a in rt.assets:
        loading_pct = 0.0
        degradation_pct = 0.0
        available = a.status == "available"
        anomaly = False
        reason = "Nominal operating envelope"

        if a.asset_type == "load" and a.zone_id in rt.latest_readings:
            load_kw = rt.latest_readings[a.zone_id].total_kw
            loading_pct = (load_kw / max(1.0, a.capacity_kw)) * 100.0
            if loading_pct > 85.0:
                anomaly = True
                reason = f"High feeder load ({loading_pct:.1f}% of capacity)"
        elif a.asset_type == "solar" and a.id in rt.solar_engine.assets:
            s = rt.solar_engine.assets[a.id]
            loading_pct = (s.actual_kw / max(1.0, a.capacity_kw)) * 100.0
            if s.curtailed_kw > 0:
                reason = f"Active solar curtailment ({s.curtailed_kw:.1f} kW)"
        elif a.asset_type == "battery" and a.id in rt.battery_engine.batteries:
            b = rt.battery_engine.batteries[a.id]
            available = b.available
            loading_pct = (abs(b.power_kw) / max(1.0, a.capacity_kw)) * 100.0
            degradation_pct = b.degradation_estimate_pct
            if not b.available:
                anomaly = True
                reason = "Battery unavailable due to active event"
            elif loading_pct > 90.0:
                anomaly = True
                reason = f"High C-rate dispatch ({loading_pct:.1f}%)"
        elif a.asset_type == "ev_charger" and a.id in rt.ev_engine.hubs:
            h = rt.ev_engine.hubs[a.id]
            loading_pct = (h.total_power_kw / max(1.0, a.capacity_kw)) * 100.0
            if loading_pct > 85.0:
                anomaly = True
                reason = f"EV hub congestion ({loading_pct:.1f}%)"

        thermal_penalty = max(0.0, ambient_c - 30.0) * 0.6
        load_penalty = max(0.0, loading_pct - 75.0) * 0.25
        unavail_penalty = 35.0 if not available else 0.0
        health_score = round(
            max(
                5.0,
                min(
                    100.0,
                    100.0
                    - degradation_pct * 2.0
                    - thermal_penalty
                    - load_penalty
                    - unavail_penalty,
                ),
            ),
            2,
        )
        priority = (
            "high"
            if health_score < 70.0 or not available
            else "medium"
            if health_score < 88.0 or anomaly
            else "low"
        )

        items.append(
            {
                "asset_id": a.id,
                "zone_id": a.zone_id,
                "name": a.name,
                "asset_type": a.asset_type,
                "available": available,
                "loading_percent": round(loading_pct, 2),
                "ambient_temp_c": round(ambient_c, 2),
                "operating_hours": operating_hours,
                "degradation_estimate_pct": round(degradation_pct, 5),
                "health_score": health_score,
                "anomaly_detected": anomaly,
                "maintenance_priority": priority,
                "explanation": reason,
                "provenance": "model_estimate",
            }
        )
    return items
