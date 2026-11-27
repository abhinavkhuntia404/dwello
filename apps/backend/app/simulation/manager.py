from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket

from app.agents.orchestrator import AgentOrchestrator
from app.automation.controller import AutomationController
from app.city.builder import AssetSpec, ZoneSpec, build_default_city
from app.database.models import (
    Asset as AssetModel,
    Checkpoint as CheckpointModel,
    Simulation as SimulationModel,
    SimulationEvent as SimulationEventModel,
    Telemetry as TelemetryModel,
    Zone as ZoneModel,
)
from app.database.session import AsyncSessionLocal
from app.demand.engine import DemandEngine, ZoneDemandConfig, ZoneDemandReading
from app.digital_twin.engine import DigitalTwinEngine
from app.ev.engine import EVEngine, EVHubState
from app.grid.engine import GridEngine, GridPowerFlowResult
from app.renewable.engine import SolarAssetState, SolarEngine
from app.scenarios.engine import (
    EventSource,
    EventType,
    ScenarioEventEngine,
    SimulationEventItem,
)
from app.simulation.clock import SimulationClock
from app.storage.engine import BatteryEngine, BatteryState
from app.weather.engine import WeatherPoint, WeatherService

logger = logging.getLogger("dwello.simulation")


@dataclass
class SimulationRuntime:
    """In-memory authoritative state for one simulation instance."""

    id: str
    name: str
    clock: SimulationClock
    zones: list[ZoneSpec]
    assets: list[AssetSpec]
    demand_engine: DemandEngine
    event_engine: ScenarioEventEngine
    weather_service: WeatherService
    solar_engine: SolarEngine
    battery_engine: BatteryEngine
    ev_engine: EVEngine
    grid_engine: GridEngine
    twin_engine: DigitalTwinEngine
    agent_orchestrator: AgentOrchestrator
    automation_controller: AutomationController
    operating_mode: str = "OBSERVE_ONLY"
    latest_readings: dict[str, ZoneDemandReading] = field(default_factory=dict)
    current_weather: WeatherPoint | None = None
    total_solar_kw: float = 0.0
    total_battery_power_kw: float = 0.0
    peak_demand_kw: float = 0.0
    history: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=3600))
    pending_telemetry: list[dict[str, Any]] = field(default_factory=list)
    telemetry_batch_size: int = 15
    runner_task: asyncio.Task[None] | None = None

    @property
    def total_demand_kw(self) -> float:
        return round(sum(r.total_kw for r in self.latest_readings.values()), 3)

    @property
    def net_import_kw(self) -> float:
        return round(
            self.total_demand_kw - self.total_solar_kw + self.total_battery_power_kw,
            3,
        )

    @property
    def renewable_share_pct(self) -> float:
        if self.total_demand_kw <= 0:
            return 0.0
        return round(
            min(100.0, (self.total_solar_kw / self.total_demand_kw) * 100.0), 2
        )

    @property
    def avg_battery_soc(self) -> float:
        bats = list(self.battery_engine.batteries.values())
        if not bats:
            return 0.0
        return round(sum(b.soc for b in bats) / len(bats), 4)

    def step_once(self) -> dict[str, Any]:
        """Advance simulation by exactly 1 fixed tick and compute zone states."""
        current_tick = self.clock.advance()
        sim_time = self.clock.simulated_time
        dt_seconds = self.clock.tick_duration_ms / 1000.0
        demand_rng = self.clock.rngs["demand"]
        ev_rng = self.clock.rngs["ev"]

        # 1. Interpolate cached/fallback weather + apply synthetic weather events
        base_weather = self.weather_service.interpolate_at(sim_time)
        temp_delta, cloud_boost, solar_drop = self.event_engine.weather_modifiers(
            current_tick
        )
        eff_temp = round(base_weather.temperature_c + temp_delta, 2)
        eff_cloud = round(min(100.0, base_weather.cloud_cover_percent + cloud_boost), 1)
        eff_rad = round(
            max(0.0, base_weather.shortwave_radiation_wm2 * (1.0 - solar_drop)), 2
        )
        self.current_weather = WeatherPoint(
            timestamp_utc=sim_time,
            temperature_c=eff_temp,
            humidity_percent=base_weather.humidity_percent,
            cloud_cover_percent=eff_cloud,
            precipitation_mm=base_weather.precipitation_mm,
            wind_speed_ms=base_weather.wind_speed_ms,
            shortwave_radiation_wm2=eff_rad,
            source=base_weather.source,
            provenance="synthetic"
            if (temp_delta > 0 or cloud_boost > 0 or solar_drop > 0)
            else base_weather.provenance,
        )

        zone_readings: dict[str, ZoneDemandReading] = {}
        zone_demands_kw: dict[str, float] = {}
        zone_demand_by_type: dict[str, float] = {}
        zone_der_by_type: dict[str, float] = {}
        total_solar = 0.0
        total_bat_power = 0.0

        for zone in self.zones:
            # 2. Step EV charging hubs in zone
            surge = self.event_engine.ev_surge_factor(zone.id, current_tick)
            ev_kw = 0.0
            for hub in self.ev_engine.hubs.values():
                if hub.zone_id == zone.id:
                    self.ev_engine.step_hub(
                        hub.asset_id,
                        tick=current_tick,
                        dt_seconds=dt_seconds,
                        rng=ev_rng,
                        surge_factor=surge,
                    )
                    ev_kw += hub.total_power_kw

            # 3. Step zone demand with weather sensitivity + AR(1) + events + EV
            event_kw = self.event_engine.demand_modifier_kw(
                zone_id=zone.id,
                base_demand_kw=zone.base_demand_kw,
                tick=current_tick,
            )
            reading = self.demand_engine.step_zone(
                zone_id=zone.id,
                sim_time=sim_time,
                rng=demand_rng,
                event_delta_kw=event_kw,
                temperature_c=eff_temp,
                humidity_percent=base_weather.humidity_percent,
                ev_load_kw=ev_kw,
            )
            zone_readings[zone.id] = reading
            zone_demands_kw[zone.id] = reading.total_kw

            # 4. Step solar generation in zone
            zone_solar_kw = 0.0
            for solar in self.solar_engine.assets.values():
                if solar.zone_id == zone.id:
                    self.solar_engine.step_asset(
                        solar.asset_id,
                        irradiance_wm2=eff_rad,
                        ambient_temp_c=eff_temp,
                        cloud_cover_percent=eff_cloud,
                        solar_drop_factor=solar_drop,
                    )
                    zone_solar_kw += solar.actual_kw
            total_solar += zone_solar_kw

            # 5. Step battery storage (peak-shaving / solar-surplus heuristic)
            bat_unavail = self.event_engine.battery_unavailable(zone.id, current_tick)
            net_zone_load = reading.total_kw - zone_solar_kw
            zone_bat_power = 0.0
            for bat in self.battery_engine.batteries.values():
                if bat.zone_id == zone.id:
                    if net_zone_load < 0:
                        req_p = abs(net_zone_load)
                    elif net_zone_load > zone.base_demand_kw * 1.15:
                        req_p = -(net_zone_load - zone.base_demand_kw * 1.15)
                    else:
                        req_p = 0.0
                    self.battery_engine.step_battery(
                        bat.asset_id,
                        requested_power_kw=req_p,
                        dt_seconds=dt_seconds,
                        available=not bat_unavail,
                    )
                    zone_bat_power += bat.power_kw
                    total_bat_power += bat.power_kw

            zone_demand_by_type[zone.zone_type] = reading.total_kw
            zone_der_by_type[zone.zone_type] = zone_solar_kw - zone_bat_power

            self.pending_telemetry.append(
                {
                    "simulation_id": self.id,
                    "tick": current_tick,
                    "asset_id": None,
                    "zone_id": zone.id,
                    "metric": "demand_kw",
                    "value": reading.total_kw,
                    "unit": "kW",
                }
            )

        self.latest_readings = zone_readings
        self.total_solar_kw = round(total_solar, 3)
        self.total_battery_power_kw = round(total_bat_power, 3)
        total_kw = self.total_demand_kw
        if total_kw > self.peak_demand_kw:
            self.peak_demand_kw = total_kw

        # 6. Run AC power-flow on IEEE 33-bus network
        grid_res: GridPowerFlowResult = self.grid_engine.run_power_flow(
            zone_demand_kw=zone_demand_by_type,
            zone_der_kw=zone_der_by_type,
        )

        # 7. Update Digital Twin with observations and detect behavioural drift
        self.twin_engine.observe(
            tick=current_tick,
            sim_time=sim_time,
            observed_zone_kw=zone_demands_kw,
            temperature_c=eff_temp,
            humidity_percent=base_weather.humidity_percent,
        )

        # 8. Coordinate 9-agent intelligence bus & calibrated forecasts
        self.agent_orchestrator.step(
            tick=current_tick,
            sim_time=sim_time,
            weather=self.current_weather,
            zones=self.zones,
            twin=self.twin_engine,
            solar_engine=self.solar_engine,
            battery_engine=self.battery_engine,
            ev_engine=self.ev_engine,
            grid_result=grid_res,
        )

        # 9. Automation & Optimization evaluation + AC power-flow validation
        zone_solar_by_id = {
            z.id: sum(
                s.actual_kw
                for s in self.solar_engine.assets.values()
                if s.zone_id == z.id
            )
            for z in self.zones
        }
        zone_flex_ev_by_id = {
            z.id: sum(
                sess.current_power_kw
                for h in self.ev_engine.hubs.values()
                if h.zone_id == z.id
                for sess in h.sessions
                if sess.flexible
            )
            for z in self.zones
        }
        self.automation_controller.evaluate_tick(
            tick=current_tick,
            operating_mode=self.operating_mode,
            zones=self.zones,
            zone_demand_kw=zone_demands_kw,
            zone_solar_kw=zone_solar_by_id,
            batteries=list(self.battery_engine.batteries.values()),
            zone_flex_ev_kw=zone_flex_ev_by_id,
            grid_engine=self.grid_engine,
            before_grid=grid_res,
            dt_seconds=dt_seconds,
        )

        active_events = self.event_engine.active_events_at(current_tick)
        tick_point = {
            "tick": current_tick,
            "simulated_time": sim_time.isoformat(),
            "total_demand_kw": total_kw,
            "total_solar_kw": self.total_solar_kw,
            "net_import_kw": self.net_import_kw,
            "renewable_share_pct": self.renewable_share_pct,
            "avg_battery_soc": self.avg_battery_soc,
            "peak_demand_kw": self.peak_demand_kw,
            "zone_demands_kw": zone_demands_kw,
            "active_event_count": len(active_events),
            "grid_converged": grid_res.converged,
            "min_voltage_pu": grid_res.min_voltage_pu,
            "max_voltage_pu": grid_res.max_voltage_pu,
            "max_line_loading_pct": grid_res.max_line_loading_pct,
            "total_losses_mw": grid_res.total_losses_mw,
            "violation_count": len(grid_res.voltage_violations)
            + len(grid_res.thermal_violations),
        }
        self.history.append(tick_point)
        return tick_point

    def reset(self) -> None:
        self.clock.reset()
        self.demand_engine.epsilon = {z.id: 0.0 for z in self.zones}
        self.latest_readings.clear()
        self.peak_demand_kw = 0.0
        self.history.clear()
        self.pending_telemetry.clear()
        for ev in self.event_engine.events.values():
            if ev.status.value != "cancelled":
                ev.update_status_for_tick(0)

    def snapshot(self) -> dict[str, Any]:
        return {
            "clock": self.clock.snapshot_state(),
            "operating_mode": self.operating_mode,
            "demand_epsilon": self.demand_engine.snapshot_state(),
            "batteries": self.battery_engine.snapshot_state(),
            "total_solar_kw": self.total_solar_kw,
            "total_battery_power_kw": self.total_battery_power_kw,
            "peak_demand_kw": self.peak_demand_kw,
            "events": self.event_engine.snapshot_state(),
            "latest_readings": {
                zid: {
                    "zone_id": r.zone_id,
                    "zone_type": r.zone_type,
                    "baseline_kw": r.baseline_kw,
                    "stochastic_kw": r.stochastic_kw,
                    "event_kw": r.event_kw,
                    "total_kw": r.total_kw,
                    "provenance": r.provenance,
                }
                for zid, r in self.latest_readings.items()
            },
        }

    def restore(self, snap: dict[str, Any]) -> None:
        self.clock.restore_state(snap["clock"])
        self.operating_mode = snap.get("operating_mode", self.operating_mode)
        self.demand_engine.restore_state(snap.get("demand_epsilon", {}))
        self.battery_engine.restore_state(snap.get("batteries", {}))
        self.total_solar_kw = float(snap.get("total_solar_kw", 0.0))
        self.total_battery_power_kw = float(snap.get("total_battery_power_kw", 0.0))
        self.peak_demand_kw = float(snap.get("peak_demand_kw", 0.0))
        self.event_engine.restore_state(snap.get("events", []))
        self.latest_readings = {
            zid: ZoneDemandReading(**rdata)
            for zid, rdata in snap.get("latest_readings", {}).items()
        }


class SimulationManager:
    """Manages active simulation runtimes, batched DB persistence, and WebSocket streams."""

    def __init__(self) -> None:
        self.runtimes: dict[str, SimulationRuntime] = {}
        self.ws_subscribers: dict[str, set[WebSocket]] = {}
        self._weather_service = WeatherService()

    async def create_simulation(
        self,
        name: str,
        seed: int,
        tick_duration_ms: int = 1000,
        speed_multiplier: int = 1,
        operating_mode: str = "OBSERVE_ONLY",
        enable_solar: bool = True,
        enable_batteries: bool = True,
        enable_ev: bool = True,
    ) -> SimulationRuntime:
        sim_id = str(uuid.uuid4())
        zones, assets = build_default_city(
            enable_solar=enable_solar,
            enable_batteries=enable_batteries,
            enable_ev=enable_ev,
        )
        zone_configs = [
            ZoneDemandConfig(
                zone_id=z.id,
                zone_type=z.zone_type,
                base_kw=z.base_demand_kw,
                max_capacity_kw=z.max_capacity_kw,
            )
            for z in zones
        ]
        clock = SimulationClock(
            master_seed=seed,
            tick_duration_ms=tick_duration_ms,
            speed_multiplier=speed_multiplier,
            status="created",
        )
        await self._weather_service.ensure_cached(origin_utc=clock.simulated_origin)
        weather_service = self._weather_service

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
                soc_min=float(a.parameters.get("min_soc", 0.10)),
                soc_max=float(a.parameters.get("max_soc", 0.95)),
                charge_efficiency=float(a.parameters.get("charge_efficiency", 0.94)),
                discharge_efficiency=float(
                    a.parameters.get("discharge_efficiency", 0.94)
                ),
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
        grid_engine = GridEngine({z.zone_type: z.id for z in zones})
        twin_engine = DigitalTwinEngine(zones=zones, assets=assets)
        agent_orchestrator = AgentOrchestrator(simulation_id=sim_id)
        automation_controller = AutomationController(controller_type="multi_agent")

        runtime = SimulationRuntime(
            id=sim_id,
            name=name,
            clock=clock,
            zones=zones,
            assets=assets,
            demand_engine=DemandEngine(zone_configs),
            event_engine=ScenarioEventEngine(),
            weather_service=weather_service,
            solar_engine=SolarEngine(solar_assets),
            battery_engine=BatteryEngine(battery_assets),
            ev_engine=ev_engine,
            grid_engine=grid_engine,
            twin_engine=twin_engine,
            agent_orchestrator=agent_orchestrator,
            automation_controller=automation_controller,
            operating_mode=operating_mode,
        )
        self.runtimes[sim_id] = runtime

        async with AsyncSessionLocal() as db:
            db.add(
                SimulationModel(
                    id=sim_id,
                    name=name,
                    seed=seed,
                    status="created",
                    tick=0,
                    tick_duration_ms=tick_duration_ms,
                    speed_multiplier=speed_multiplier,
                    configuration={
                        "operating_mode": operating_mode,
                        "enable_solar": enable_solar,
                        "enable_batteries": enable_batteries,
                        "enable_ev": enable_ev,
                    },
                )
            )
            for z in zones:
                db.add(
                    ZoneModel(
                        id=z.id,
                        simulation_id=sim_id,
                        name=z.name,
                        zone_type=z.zone_type,
                        latitude=z.latitude,
                        longitude=z.longitude,
                        metadata_json={
                            "base_demand_kw": z.base_demand_kw,
                            "max_capacity_kw": z.max_capacity_kw,
                            "population_or_occupancy": z.population_or_occupancy,
                            "provenance": z.provenance,
                        },
                    )
                )
            for a in assets:
                db.add(
                    AssetModel(
                        id=a.id,
                        simulation_id=sim_id,
                        zone_id=a.zone_id,
                        name=a.name,
                        asset_type=a.asset_type,
                        capacity_kw=a.capacity_kw,
                        capacity_kwh=a.capacity_kwh,
                        parameters=a.parameters,
                        status=a.status,
                    )
                )
            await db.commit()

        return runtime

    def get_runtime(self, sim_id: str) -> SimulationRuntime:
        if sim_id not in self.runtimes:
            raise KeyError(f"Simulation {sim_id} not found")
        return self.runtimes[sim_id]

    async def flush_telemetry(self, runtime: SimulationRuntime) -> None:
        if not runtime.pending_telemetry:
            return
        batch = runtime.pending_telemetry[:]
        runtime.pending_telemetry.clear()
        async with AsyncSessionLocal() as db:
            for item in batch:
                db.add(TelemetryModel(**item))
            await db.commit()

    async def _persist_status(self, runtime: SimulationRuntime) -> None:
        async with AsyncSessionLocal() as db:
            row = await db.get(SimulationModel, runtime.id)
            if row is not None:
                row.status = runtime.clock.status
                row.tick = runtime.clock.tick
                row.speed_multiplier = runtime.clock.speed_multiplier
                if runtime.clock.status == "running" and row.started_at is None:
                    row.started_at = datetime.now(timezone.utc)
                await db.commit()

    async def _broadcast_tick(
        self, runtime: SimulationRuntime, tick_point: dict[str, Any]
    ) -> None:
        subscribers = list(self.ws_subscribers.get(runtime.id, set()))
        if not subscribers:
            return
        payload = {
            "type": "simulation.tick",
            "simulation_id": runtime.id,
            "status": runtime.clock.status,
            "operating_mode": runtime.operating_mode,
            "speed_multiplier": runtime.clock.speed_multiplier,
            "behind_ms": round(runtime.clock.behind_ms, 2),
            "total_battery_power_kw": runtime.total_battery_power_kw,
            "current_weather": {
                "timestamp_utc": runtime.current_weather.timestamp_utc.isoformat(),
                "temperature_c": runtime.current_weather.temperature_c,
                "humidity_percent": runtime.current_weather.humidity_percent,
                "cloud_cover_percent": runtime.current_weather.cloud_cover_percent,
                "precipitation_mm": runtime.current_weather.precipitation_mm,
                "wind_speed_ms": runtime.current_weather.wind_speed_ms,
                "shortwave_radiation_wm2": runtime.current_weather.shortwave_radiation_wm2,
                "source": runtime.current_weather.source,
                "provenance": runtime.current_weather.provenance,
            }
            if runtime.current_weather
            else None,
            **tick_point,
            "zones": [
                {
                    "id": z.id,
                    "name": z.name,
                    "zone_type": z.zone_type,
                    "current_demand_kw": runtime.latest_readings[z.id].total_kw
                    if z.id in runtime.latest_readings
                    else 0.0,
                    "baseline_kw": runtime.latest_readings[z.id].baseline_kw
                    if z.id in runtime.latest_readings
                    else 0.0,
                    "stochastic_kw": runtime.latest_readings[z.id].stochastic_kw
                    if z.id in runtime.latest_readings
                    else 0.0,
                    "event_kw": runtime.latest_readings[z.id].event_kw
                    if z.id in runtime.latest_readings
                    else 0.0,
                }
                for z in runtime.zones
            ],
        }
        dead: list[WebSocket] = []
        for ws in subscribers:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.unsubscribe_ws(runtime.id, ws)

    async def _run_loop(self, runtime: SimulationRuntime) -> None:
        logger.info("Simulation %s loop started", runtime.id)
        try:
            while runtime.clock.status == "running":
                t0 = time.perf_counter()
                tick_point = runtime.step_once()
                if len(runtime.pending_telemetry) >= runtime.telemetry_batch_size:
                    await self.flush_telemetry(runtime)
                await self._broadcast_tick(runtime, tick_point)

                target_interval_s = (
                    runtime.clock.tick_duration_ms / 1000.0
                ) / runtime.clock.speed_multiplier
                elapsed_s = time.perf_counter() - t0
                if elapsed_s > target_interval_s:
                    runtime.clock.behind_ms = (elapsed_s - target_interval_s) * 1000.0
                    await asyncio.sleep(0)
                else:
                    runtime.clock.behind_ms = 0.0
                    await asyncio.sleep(target_interval_s - elapsed_s)
        except asyncio.CancelledError:
            pass
        finally:
            await self.flush_telemetry(runtime)
            await self._persist_status(runtime)
            logger.info("Simulation %s loop stopped at tick %d", runtime.id, runtime.clock.tick)

    async def start(self, sim_id: str) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        if runtime.clock.status == "running":
            return runtime
        runtime.clock.status = "running"
        await self._persist_status(runtime)
        runtime.runner_task = asyncio.create_task(self._run_loop(runtime))
        return runtime

    async def pause(self, sim_id: str) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        runtime.clock.status = "paused"
        if runtime.runner_task and not runtime.runner_task.done():
            runtime.runner_task.cancel()
            try:
                await runtime.runner_task
            except asyncio.CancelledError:
                pass
        await self.flush_telemetry(runtime)
        await self._persist_status(runtime)
        return runtime

    async def step(self, sim_id: str) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        if runtime.clock.status == "running":
            raise ValueError("Pause simulation before single-stepping")
        if runtime.clock.status == "created":
            runtime.clock.status = "paused"
        tick_point = runtime.step_once()
        await self.flush_telemetry(runtime)
        await self._persist_status(runtime)
        await self._broadcast_tick(runtime, tick_point)
        return runtime

    async def reset(self, sim_id: str) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        if runtime.clock.status == "running":
            await self.pause(sim_id)
        runtime.reset()
        await self._persist_status(runtime)
        return runtime

    async def set_speed(self, sim_id: str, speed: int) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        runtime.clock.set_speed(speed)
        await self._persist_status(runtime)
        return runtime

    async def save_checkpoint(
        self, sim_id: str, label: str | None = None
    ) -> CheckpointModel:
        runtime = self.get_runtime(sim_id)
        await self.flush_telemetry(runtime)
        cp = CheckpointModel(
            id=str(uuid.uuid4()),
            simulation_id=runtime.id,
            tick=runtime.clock.tick,
            label=label,
            state_snapshot=runtime.snapshot(),
        )
        async with AsyncSessionLocal() as db:
            db.add(cp)
            await db.commit()
            await db.refresh(cp)
        return cp

    async def restore_checkpoint(
        self, sim_id: str, checkpoint_id: str
    ) -> SimulationRuntime:
        runtime = self.get_runtime(sim_id)
        if runtime.clock.status == "running":
            await self.pause(sim_id)
        async with AsyncSessionLocal() as db:
            cp = await db.get(CheckpointModel, checkpoint_id)
            if cp is None or cp.simulation_id != sim_id:
                raise KeyError(f"Checkpoint {checkpoint_id} not found")
            runtime.restore(cp.state_snapshot)
        await self._persist_status(runtime)
        return runtime

    async def inject_event(
        self,
        sim_id: str,
        event_type: EventType,
        affected_zone_id: str | None,
        severity: float,
        start_tick: int | None,
        duration_ticks: int,
        source: EventSource = EventSource.USER,
        parameters: dict[str, Any] | None = None,
    ) -> SimulationEventItem:
        runtime = self.get_runtime(sim_id)
        if affected_zone_id is not None and not any(
            z.id == affected_zone_id for z in runtime.zones
        ):
            raise ValueError(f"Unknown zone_id: {affected_zone_id}")

        effective_start = (
            runtime.clock.tick + 1 if start_tick is None else max(0, start_tick)
        )
        item = runtime.event_engine.add_event(
            event_type=event_type,
            affected_zone_id=affected_zone_id,
            severity=severity,
            start_tick=effective_start,
            duration_ticks=duration_ticks,
            current_tick=runtime.clock.tick,
            source=source,
            parameters=parameters,
        )
        async with AsyncSessionLocal() as db:
            db.add(
                SimulationEventModel(
                    id=item.id,
                    simulation_id=sim_id,
                    tick=item.start_tick,
                    event_type=item.event_type.value,
                    severity=item.severity,
                    duration_ticks=item.duration_ticks,
                    affected_zone=item.affected_zone_id,
                    parameters={
                        "source": item.source.value,
                        **(item.parameters or {}),
                    },
                )
            )
            await db.commit()
        return item

    def cancel_event(self, sim_id: str, event_id: str) -> SimulationEventItem:
        runtime = self.get_runtime(sim_id)
        return runtime.event_engine.cancel_event(event_id)

    def subscribe_ws(self, sim_id: str, ws: WebSocket) -> None:
        self.ws_subscribers.setdefault(sim_id, set()).add(ws)

    def unsubscribe_ws(self, sim_id: str, ws: WebSocket) -> None:
        subs = self.ws_subscribers.get(sim_id)
        if subs and ws in subs:
            subs.remove(ws)


simulation_manager = SimulationManager()
