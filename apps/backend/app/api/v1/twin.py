from __future__ import annotations

import uuid
from fastapi import APIRouter, HTTPException

from app.database.models import TwinVersion as TwinVersionModel
from app.database.session import AsyncSessionLocal
from app.simulation.manager import SimulationRuntime, simulation_manager

router = APIRouter(tags=["digital_twin"])


def _get_runtime_or_404(sim_id: str) -> SimulationRuntime:
    try:
        return simulation_manager.get_runtime(sim_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/simulations/{sim_id}/twin")
async def get_twin_state(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    state = rt.twin_engine.get_state()

    # Enrich with live asset operating states sharing exact backend IDs
    live_assets = []
    for a in rt.assets:
        live_info: dict = {
            "id": a.id,
            "zone_id": a.zone_id,
            "name": a.name,
            "asset_type": a.asset_type,
            "capacity_kw": a.capacity_kw,
            "capacity_kwh": a.capacity_kwh,
            "status": a.status,
            "provenance": a.provenance,
        }
        if a.asset_type == "solar" and a.id in rt.solar_engine.assets:
            s = rt.solar_engine.assets[a.id]
            live_info["actual_kw"] = s.actual_kw
            live_info["available_kw"] = s.available_kw
            live_info["curtailed_kw"] = s.curtailed_kw
        elif a.asset_type == "battery" and a.id in rt.battery_engine.batteries:
            b = rt.battery_engine.batteries[a.id]
            live_info["soc"] = b.soc
            live_info["power_kw"] = b.power_kw
            live_info["available"] = b.available
            live_info["degradation_estimate_pct"] = b.degradation_estimate_pct
        elif a.asset_type == "ev_charger" and a.id in rt.ev_engine.hubs:
            h = rt.ev_engine.hubs[a.id]
            live_info["power_kw"] = h.total_power_kw
            live_info["active_sessions"] = sum(
                1 for sess in h.sessions if sess.is_active_at(rt.clock.tick)
            )
        elif a.asset_type == "load" and a.zone_id in rt.latest_readings:
            live_info["power_kw"] = rt.latest_readings[a.zone_id].total_kw

        live_assets.append(live_info)

    state["assets"] = live_assets
    return state


@router.get("/simulations/{sim_id}/twin/versions")
async def get_twin_versions(sim_id: str) -> list[dict]:
    rt = _get_runtime_or_404(sim_id)
    return [
        {
            "version_number": v.version_number,
            "model_type": v.model_type,
            "zone_params": v.zone_params,
            "validation_metrics": v.validation_metrics,
            "approved": v.approved,
            "reason": v.reason,
            "is_active": v.version_number == rt.twin_engine.active_version,
            "created_at": v.created_at.isoformat(),
        }
        for v in rt.twin_engine.versions
    ]


@router.post("/simulations/{sim_id}/twin/calibrate")
async def calibrate_twin(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    ver = rt.twin_engine.calibrate()
    async with AsyncSessionLocal() as db:
        db.add(
            TwinVersionModel(
                id=str(uuid.uuid4()),
                simulation_id=sim_id,
                version_number=ver.version_number,
                model_type=ver.model_type,
                parameters=ver.zone_params,
                validation_metrics=ver.validation_metrics,
                approved=ver.approved,
            )
        )
        await db.commit()
    return {
        "version_number": ver.version_number,
        "model_type": ver.model_type,
        "zone_params": ver.zone_params,
        "validation_metrics": ver.validation_metrics,
        "approved": ver.approved,
        "reason": ver.reason,
        "active_version": rt.twin_engine.active_version,
        "created_at": ver.created_at.isoformat(),
    }


@router.post("/simulations/{sim_id}/twin/rollback/{version_number}")
async def rollback_twin(sim_id: str, version_number: int) -> dict:
    rt = _get_runtime_or_404(sim_id)
    try:
        ver = rt.twin_engine.rollback(version_number)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "active_version": rt.twin_engine.active_version,
        "restored_version": ver.version_number,
        "zone_params": ver.zone_params,
    }


@router.get("/simulations/{sim_id}/behaviour")
async def get_behaviour(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    state = rt.twin_engine.get_state()
    return {
        "active_version": state["active_version"],
        "any_drift_detected": state["any_drift_detected"],
        "zones": state["zones"],
    }
