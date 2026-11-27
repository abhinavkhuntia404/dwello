from __future__ import annotations

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.maintenance.engine import compute_asset_health
from app.scenarios.engine import EventSource, EventType, SimulationEventItem
from app.schemas.simulation import (
    AssetResponse,
    CheckpointCreateRequest,
    CheckpointResponse,
    CheckpointRestoreRequest,
    EventCreateRequest,
    EventResponse,
    OperatingModeRequest,
    SimulationCreateRequest,
    SimulationResponse,
    SpeedUpdateRequest,
    TickTelemetryPoint,
    WeatherSnapshotResponse,
    ZoneStateResponse,
)
from app.simulation.manager import SimulationRuntime, simulation_manager

router = APIRouter(tags=["simulations"])


def _serialize_event(ev: SimulationEventItem) -> EventResponse:
    return EventResponse(
        id=ev.id,
        event_type=ev.event_type.value,
        affected_zone_id=ev.affected_zone_id,
        severity=ev.severity,
        start_tick=ev.start_tick,
        duration_ticks=ev.duration_ticks,
        end_tick=ev.end_tick,
        source=ev.source.value,
        status=ev.status.value,
        parameters=ev.parameters,
        created_at=ev.created_at,
    )


def _serialize_simulation(rt: SimulationRuntime) -> SimulationResponse:
    zones = []
    for z in rt.zones:
        r = rt.latest_readings.get(z.id)
        zones.append(
            ZoneStateResponse(
                id=z.id,
                name=z.name,
                zone_type=z.zone_type,
                latitude=z.latitude,
                longitude=z.longitude,
                base_demand_kw=z.base_demand_kw,
                max_capacity_kw=z.max_capacity_kw,
                population_or_occupancy=z.population_or_occupancy,
                current_demand_kw=r.total_kw if r else 0.0,
                baseline_kw=r.baseline_kw if r else 0.0,
                stochastic_kw=r.stochastic_kw if r else 0.0,
                event_kw=r.event_kw if r else 0.0,
                provenance=z.provenance,
            )
        )

    active_events = [
        _serialize_event(ev)
        for ev in rt.event_engine.active_events_at(rt.clock.tick)
    ]

    return SimulationResponse(
        id=rt.id,
        name=rt.name,
        seed=rt.clock.master_seed,
        status=rt.clock.status,
        tick=rt.clock.tick,
        tick_duration_ms=rt.clock.tick_duration_ms,
        speed_multiplier=rt.clock.speed_multiplier,
        operating_mode=rt.operating_mode,
        simulated_time=rt.clock.simulated_time,
        behind_ms=round(rt.clock.behind_ms, 2),
        total_demand_kw=rt.total_demand_kw,
        total_solar_kw=rt.total_solar_kw,
        total_battery_power_kw=rt.total_battery_power_kw,
        net_import_kw=rt.net_import_kw,
        renewable_share_pct=rt.renewable_share_pct,
        avg_battery_soc=rt.avg_battery_soc,
        peak_demand_kw=rt.peak_demand_kw,
        active_event_count=len(active_events),
        current_weather=WeatherSnapshotResponse(
            timestamp_utc=rt.current_weather.timestamp_utc,
            temperature_c=rt.current_weather.temperature_c,
            humidity_percent=rt.current_weather.humidity_percent,
            cloud_cover_percent=rt.current_weather.cloud_cover_percent,
            precipitation_mm=rt.current_weather.precipitation_mm,
            wind_speed_ms=rt.current_weather.wind_speed_ms,
            shortwave_radiation_wm2=rt.current_weather.shortwave_radiation_wm2,
            source=rt.current_weather.source,
            provenance=rt.current_weather.provenance,
        )
        if rt.current_weather
        else None,
        zones=zones,
        active_events=active_events,
        recent_history=[TickTelemetryPoint(**pt) for pt in list(rt.history)[-120:]],
    )


def _get_runtime_or_404(sim_id: str) -> SimulationRuntime:
    try:
        return simulation_manager.get_runtime(sim_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/simulations", response_model=SimulationResponse, status_code=201)
async def create_simulation(req: SimulationCreateRequest) -> SimulationResponse:
    try:
        rt = await simulation_manager.create_simulation(
            name=req.name,
            seed=req.seed,
            tick_duration_ms=req.tick_duration_ms,
            speed_multiplier=req.speed_multiplier,
            operating_mode=req.operating_mode,
            enable_solar=req.enable_solar,
            enable_batteries=req.enable_batteries,
            enable_ev=req.enable_ev,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _serialize_simulation(rt)


@router.get("/simulations", response_model=list[SimulationResponse])
async def list_simulations() -> list[SimulationResponse]:
    return [_serialize_simulation(rt) for rt in simulation_manager.runtimes.values()]


@router.get("/simulations/{sim_id}", response_model=SimulationResponse)
async def get_simulation(sim_id: str) -> SimulationResponse:
    return _serialize_simulation(_get_runtime_or_404(sim_id))


@router.post("/simulations/{sim_id}/start", response_model=SimulationResponse)
async def start_simulation(sim_id: str) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    rt = await simulation_manager.start(sim_id)
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/pause", response_model=SimulationResponse)
async def pause_simulation(sim_id: str) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    rt = await simulation_manager.pause(sim_id)
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/resume", response_model=SimulationResponse)
async def resume_simulation(sim_id: str) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    rt = await simulation_manager.start(sim_id)
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/step", response_model=SimulationResponse)
async def step_simulation(sim_id: str) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    try:
        rt = await simulation_manager.step(sim_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/reset", response_model=SimulationResponse)
async def reset_simulation(sim_id: str) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    rt = await simulation_manager.reset(sim_id)
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/speed", response_model=SimulationResponse)
async def set_simulation_speed(
    sim_id: str, req: SpeedUpdateRequest
) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    try:
        rt = await simulation_manager.set_speed(sim_id, req.speed_multiplier)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/mode", response_model=SimulationResponse)
async def set_operating_mode(
    sim_id: str, req: OperatingModeRequest
) -> SimulationResponse:
    rt = _get_runtime_or_404(sim_id)
    rt.operating_mode = req.mode
    return _serialize_simulation(rt)


@router.post("/simulations/{sim_id}/checkpoint", response_model=CheckpointResponse)
async def save_checkpoint(
    sim_id: str, req: CheckpointCreateRequest
) -> CheckpointResponse:
    _get_runtime_or_404(sim_id)
    cp = await simulation_manager.save_checkpoint(sim_id, label=req.label)
    return CheckpointResponse(
        id=cp.id,
        simulation_id=cp.simulation_id,
        tick=cp.tick,
        label=cp.label,
        created_at=cp.created_at,
    )


@router.post("/simulations/{sim_id}/restore", response_model=SimulationResponse)
async def restore_checkpoint(
    sim_id: str, req: CheckpointRestoreRequest
) -> SimulationResponse:
    _get_runtime_or_404(sim_id)
    try:
        rt = await simulation_manager.restore_checkpoint(sim_id, req.checkpoint_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _serialize_simulation(rt)


@router.get("/simulations/{sim_id}/zones", response_model=list[ZoneStateResponse])
async def get_zones(sim_id: str) -> list[ZoneStateResponse]:
    return _serialize_simulation(_get_runtime_or_404(sim_id)).zones


@router.get("/simulations/{sim_id}/assets", response_model=list[AssetResponse])
async def get_assets(sim_id: str) -> list[AssetResponse]:
    rt = _get_runtime_or_404(sim_id)
    return [
        AssetResponse(
            id=a.id,
            zone_id=a.zone_id,
            name=a.name,
            asset_type=a.asset_type,
            capacity_kw=a.capacity_kw,
            capacity_kwh=a.capacity_kwh,
            parameters=a.parameters,
            status=a.status,
            provenance=a.provenance,
        )
        for a in rt.assets
    ]


@router.get("/simulations/{sim_id}/events", response_model=list[EventResponse])
async def list_events(sim_id: str) -> list[EventResponse]:
    rt = _get_runtime_or_404(sim_id)
    for ev in rt.event_engine.events.values():
        ev.update_status_for_tick(rt.clock.tick)
    return [_serialize_event(ev) for ev in rt.event_engine.events.values()]


@router.post("/simulations/{sim_id}/events", response_model=EventResponse, status_code=201)
async def inject_event(sim_id: str, req: EventCreateRequest) -> EventResponse:
    _get_runtime_or_404(sim_id)
    try:
        ev_type = EventType(req.event_type)
        ev_source = EventSource(req.source)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        item = await simulation_manager.inject_event(
            sim_id=sim_id,
            event_type=ev_type,
            affected_zone_id=req.affected_zone_id,
            severity=req.severity,
            start_tick=req.start_tick,
            duration_ticks=req.duration_ticks,
            source=ev_source,
            parameters=req.parameters,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _serialize_event(item)


@router.delete("/simulations/{sim_id}/events/{event_id}", response_model=EventResponse)
async def cancel_event(sim_id: str, event_id: str) -> EventResponse:
    _get_runtime_or_404(sim_id)
    try:
        item = simulation_manager.cancel_event(sim_id, event_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _serialize_event(item)


@router.get("/simulations/{sim_id}/grid/topology")
async def get_grid_topology(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    return rt.grid_engine.get_topology()


@router.get("/simulations/{sim_id}/grid/state")
async def get_grid_state(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    res = rt.grid_engine.latest_result
    if res is None:
        return {
            "converged": False,
            "provenance": "not_yet_solved",
            "ext_grid_import_mw": 0.0,
            "total_load_mw": 0.0,
            "total_gen_mw": 0.0,
            "total_losses_mw": 0.0,
            "min_voltage_pu": 1.0,
            "max_voltage_pu": 1.0,
            "max_line_loading_pct": 0.0,
            "voltage_violations": [],
            "thermal_violations": [],
            "buses": [],
            "lines": [],
        }
    return {
        "converged": res.converged,
        "provenance": res.provenance,
        "ext_grid_import_mw": res.ext_grid_import_mw,
        "total_load_mw": res.total_load_mw,
        "total_gen_mw": res.total_gen_mw,
        "total_losses_mw": res.total_losses_mw,
        "min_voltage_pu": res.min_voltage_pu,
        "max_voltage_pu": res.max_voltage_pu,
        "max_line_loading_pct": res.max_line_loading_pct,
        "voltage_violations": res.voltage_violations,
        "thermal_violations": res.thermal_violations,
        "buses": res.buses,
        "lines": res.lines,
    }


@router.get("/simulations/{sim_id}/asset-health")
async def get_asset_health(sim_id: str) -> list[dict]:
    rt = _get_runtime_or_404(sim_id)
    return compute_asset_health(rt)


@router.get("/simulations/{sim_id}/history/{tick}")
async def get_history_tick(sim_id: str, tick: int) -> dict:
    rt = _get_runtime_or_404(sim_id)
    match = next((pt for pt in rt.history if pt["tick"] == tick), None)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Tick {tick} not found in history")
    return {"read_only": True, **match}


@router.websocket("/ws/simulations/{sim_id}")
async def simulation_websocket(websocket: WebSocket, sim_id: str) -> None:
    try:
        rt = simulation_manager.get_runtime(sim_id)
    except KeyError:
        await websocket.close(code=4404)
        return

    await websocket.accept()
    simulation_manager.subscribe_ws(sim_id, websocket)
    try:
        await websocket.send_json(
            {
                "type": "simulation.snapshot",
                "simulation": _serialize_simulation(rt).model_dump(mode="json"),
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        simulation_manager.unsubscribe_ws(sim_id, websocket)
    except Exception:
        simulation_manager.unsubscribe_ws(sim_id, websocket)
