from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.simulation.manager import SimulationRuntime, simulation_manager

router = APIRouter(tags=["automation"])


class AutomationModeUpdate(BaseModel):
    operating_mode: str | None = Field(
        default=None,
        pattern="^(AUTONOMOUS|MANUAL|OBSERVE_ONLY|EMERGENCY_SIMULATION)$",
    )
    controller_type: str | None = Field(
        default=None,
        pattern="^(baseline|centralized|multi_agent)$",
    )


def _get_runtime_or_404(sim_id: str) -> SimulationRuntime:
    try:
        return simulation_manager.get_runtime(sim_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/simulations/{sim_id}/automation")
async def get_automation_status(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    return rt.automation_controller.get_status(rt.operating_mode)


@router.post("/simulations/{sim_id}/automation/mode")
async def update_automation_mode(
    sim_id: str, req: AutomationModeUpdate
) -> dict:
    rt = _get_runtime_or_404(sim_id)
    if req.operating_mode is not None:
        rt.operating_mode = req.operating_mode
    if req.controller_type is not None:
        rt.automation_controller.controller_type = req.controller_type
    return rt.automation_controller.get_status(rt.operating_mode)


@router.get("/simulations/{sim_id}/automation/decisions")
async def get_automation_decisions(sim_id: str) -> list[dict]:
    rt = _get_runtime_or_404(sim_id)
    return [
        {
            "decision_id": d.decision_id,
            "tick": d.tick,
            "proposed_by": d.proposed_by,
            "controller_type": d.controller_type,
            "operating_mode": d.operating_mode,
            "triggering_observation": d.triggering_observation,
            "proposal": d.proposal,
            "objective_value": d.objective_value,
            "constraints_checked": d.constraints_checked,
            "validation_status": d.validation_status,
            "rejection_reason": d.rejection_reason,
            "fallback_used": d.fallback_used,
            "before_state": d.before_state,
            "after_state": d.after_state,
            "created_at": d.created_at.isoformat(),
        }
        for d in reversed(list(rt.automation_controller.decisions)[-60:])
    ]


@router.post("/simulations/{sim_id}/automation/decisions/{decision_id}/approve")
async def approve_manual_decision(sim_id: str, decision_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    try:
        prop = rt.automation_controller.approve_decision(decision_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "decision_id": decision_id,
        "status": "accepted",
        "battery_setpoints_kw": prop.battery_setpoints_kw,
    }


@router.get("/simulations/{sim_id}/automation/constraints")
async def get_automation_constraints(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    res = rt.grid_engine.latest_result
    return {
        "voltage_min_pu": rt.grid_engine.V_MIN_PU,
        "voltage_max_pu": rt.grid_engine.V_MAX_PU,
        "line_thermal_limit_pct": rt.grid_engine.LINE_LIMIT_PCT,
        "voltage_violations": res.voltage_violations if res else [],
        "thermal_violations": res.thermal_violations if res else [],
    }
