from __future__ import annotations

import csv
import io
import math
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.agents.orchestrator import AgentOrchestrator
from app.automation.controller import AutomationController
from app.city.builder import build_default_city
from app.demand.engine import DemandEngine, ZoneDemandConfig
from app.digital_twin.engine import DigitalTwinEngine
from app.ev.engine import EVEngine, EVHubState
from app.grid.engine import GridEngine
from app.renewable.engine import SolarAssetState, SolarEngine
from app.scenarios.engine import EventSource, EventType, ScenarioEventEngine
from app.simulation.clock import SimulationClock
from app.simulation.manager import SimulationRuntime
from app.storage.engine import BatteryEngine, BatteryState
from app.weather.engine import DeterministicFallbackWeatherProvider, WeatherService


@dataclass
class ExperimentEventSpec:
    event_type: str
    severity: float
    start_tick: int
    duration_ticks: int
    zone_type: str | None = None  # None = citywide


@dataclass
class ExperimentResult:
    experiment_id: str
    name: str
    seed: int
    duration_ticks: int
    scenario_name: str
    events: list[dict[str, Any]]
    controllers: dict[str, dict[str, Any]]
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ResearchService:
    """
    Runs reproducible controller benchmarks (baseline vs centralized vs multi_agent)
    under identical seeds, weather, and disturbance schedules.
    """

    def __init__(self) -> None:
        self.experiments: dict[str, ExperimentResult] = {}

    async def _build_isolated_runtime(
        self,
        seed: int,
        controller_type: str,
        weather_service: WeatherService,
        events: list[ExperimentEventSpec],
    ) -> SimulationRuntime:
        zones, assets = build_default_city()
        zone_configs = [
            ZoneDemandConfig(
                zone_id=z.id,
                zone_type=z.zone_type,
                base_kw=z.base_demand_kw,
                max_capacity_kw=z.max_capacity_kw,
            )
            for z in zones
        ]
        clock = SimulationClock(master_seed=seed, tick_duration_ms=1000, speed_multiplier=1)
        solar_assets = [
            SolarAssetState(asset_id=a.id, zone_id=a.zone_id, rated_kw=a.capacity_kw)
            for a in assets
            if a.asset_type == "solar"
        ]
        battery_assets = [
            BatteryState(
                asset_id=a.id,
                zone_id=a.zone_id,
                capacity_kwh=a.capacity_kwh or 600.0,
                max_charge_kw=a.capacity_kw,
                max_discharge_kw=a.capacity_kw,
                soc=float(a.parameters.get("initial_soc", 0.55)),
            )
            for a in assets
            if a.asset_type == "battery"
        ]
        ev_hubs = [
            EVHubState(asset_id=a.id, zone_id=a.zone_id, max_hub_kw=a.capacity_kw)
            for a in assets
            if a.asset_type == "ev_charger"
        ]
        ev_engine = EVEngine(ev_hubs)
        ev_engine.seed_initial_sessions(clock.rngs["ev"])

        event_engine = ScenarioEventEngine()
        zone_by_type = {z.zone_type: z.id for z in zones}
        for ev in events:
            event_engine.add_event(
                event_type=EventType(ev.event_type),
                affected_zone_id=zone_by_type.get(ev.zone_type) if ev.zone_type else None,
                severity=ev.severity,
                start_tick=ev.start_tick,
                duration_ticks=ev.duration_ticks,
                current_tick=0,
                source=EventSource.EXPERIMENT,
            )

        op_mode = "OBSERVE_ONLY" if controller_type == "baseline" else "AUTONOMOUS"
        return SimulationRuntime(
            id=f"exp-{controller_type}",
            name=f"Experiment ({controller_type})",
            clock=clock,
            zones=zones,
            assets=assets,
            demand_engine=DemandEngine(zone_configs),
            event_engine=event_engine,
            weather_service=weather_service,
            solar_engine=SolarEngine(solar_assets),
            battery_engine=BatteryEngine(battery_assets),
            ev_engine=ev_engine,
            grid_engine=GridEngine(zone_by_type),
            twin_engine=DigitalTwinEngine(zones=zones, assets=assets),
            agent_orchestrator=AgentOrchestrator(simulation_id=f"exp-{controller_type}"),
            automation_controller=AutomationController(controller_type=controller_type),
            operating_mode=op_mode,
        )

    async def run_comparison(
        self,
        name: str,
        seed: int,
        duration_ticks: int,
        scenario_name: str,
        events: list[ExperimentEventSpec],
    ) -> ExperimentResult:
        # Use deterministic weather aligned to clock origin so all 3 controllers see identical weather
        weather_service = WeatherService(provider=DeterministicFallbackWeatherProvider())
        origin = SimulationClock(master_seed=seed).simulated_origin
        await weather_service.ensure_cached(origin_utc=origin)

        controllers_out: dict[str, dict[str, Any]] = {}
        for ctrl in ("baseline", "centralized", "multi_agent"):
            rt = await self._build_isolated_runtime(
                seed=seed,
                controller_type=ctrl,
                weather_service=weather_service,
                events=events,
            )
            t0 = time.perf_counter()
            total_energy_kwh = 0.0
            total_losses_kwh = 0.0
            voltage_violations = 0
            thermal_violations = 0
            violation_ticks = 0

            for _ in range(duration_ticks):
                pt = rt.step_once()
                total_energy_kwh += pt["total_demand_kw"] / 3600.0
                total_losses_kwh += (pt["total_losses_mw"] * 1000.0) / 3600.0
                grid_res = rt.grid_engine.latest_result
                if grid_res:
                    vv = len(grid_res.voltage_violations)
                    tv = len(grid_res.thermal_violations)
                    voltage_violations += vv
                    thermal_violations += tv
                    if vv + tv > 0:
                        violation_ticks += 1

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            twin_state = rt.twin_engine.get_state()
            maes = [z["mae_kw"] for z in twin_state["zones"]]
            rmses = [z["rmse_kw"] for z in twin_state["zones"]]
            avg_deg = (
                sum(b.degradation_estimate_pct for b in rt.battery_engine.batteries.values())
                / max(1, len(rt.battery_engine.batteries))
            )
            # Tariff assumption: $0.11 / kWh (documented synthetic tariff)
            energy_cost_usd = total_energy_kwh * 0.11

            controllers_out[ctrl] = {
                "controller_type": ctrl,
                "peak_demand_kw": round(rt.peak_demand_kw, 2),
                "total_energy_kwh": round(total_energy_kwh, 3),
                "energy_cost_usd": round(energy_cost_usd, 3),
                "total_losses_kwh": round(total_losses_kwh, 4),
                "voltage_violations": voltage_violations,
                "thermal_violations": thermal_violations,
                "violation_ticks": violation_ticks,
                "mae_kw": round(sum(maes) / max(1, len(maes)), 2),
                "rmse_kw": round(sum(rmses) / max(1, len(rmses)), 2),
                "battery_degradation_pct": round(avg_deg, 5),
                "accepted_decisions": rt.automation_controller.accepted_count,
                "rejected_proposals": rt.automation_controller.rejected_count,
                "fallback_activations": rt.automation_controller.fallback_count,
                "runtime_ms": round(elapsed_ms, 2),
            }

        exp = ExperimentResult(
            experiment_id=str(uuid.uuid4()),
            name=name,
            seed=seed,
            duration_ticks=duration_ticks,
            scenario_name=scenario_name,
            events=[
                {
                    "event_type": e.event_type,
                    "severity": e.severity,
                    "start_tick": e.start_tick,
                    "duration_ticks": e.duration_ticks,
                    "zone_type": e.zone_type,
                }
                for e in events
            ],
            controllers=controllers_out,
        )
        self.experiments[exp.experiment_id] = exp
        return exp

    def export_csv(self, exp: ExperimentResult) -> str:
        buf = io.StringIO()
        fields = [
            "experiment_id",
            "name",
            "seed",
            "scenario_name",
            "controller_type",
            "peak_demand_kw",
            "total_energy_kwh",
            "energy_cost_usd",
            "total_losses_kwh",
            "voltage_violations",
            "thermal_violations",
            "violation_ticks",
            "mae_kw",
            "rmse_kw",
            "battery_degradation_pct",
            "accepted_decisions",
            "rejected_proposals",
            "fallback_activations",
            "runtime_ms",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for ctrl, metrics in exp.controllers.items():
            writer.writerow(
                {
                    "experiment_id": exp.experiment_id,
                    "name": exp.name,
                    "seed": exp.seed,
                    "scenario_name": exp.scenario_name,
                    **metrics,
                }
            )
        return buf.getvalue()


research_service = ResearchService()
