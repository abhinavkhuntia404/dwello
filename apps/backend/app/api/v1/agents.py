from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.simulation.manager import SimulationRuntime, simulation_manager

router = APIRouter(tags=["agents"])


def _get_runtime_or_404(sim_id: str) -> SimulationRuntime:
    try:
        return simulation_manager.get_runtime(sim_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/simulations/{sim_id}/agents")
async def get_agents_status(sim_id: str) -> list[dict]:
    rt = _get_runtime_or_404(sim_id)
    return [
        st.model_dump(mode="json")
        for st in rt.agent_orchestrator.statuses.values()
    ]


@router.get("/simulations/{sim_id}/agents/messages")
async def get_agent_messages(
    sim_id: str,
    sender: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    rt = _get_runtime_or_404(sim_id)
    msgs = list(rt.agent_orchestrator.messages)
    if sender:
        msgs = [m for m in msgs if m.sender.value == sender]
    return [m.model_dump(mode="json") for m in reversed(msgs[-limit:])]


@router.get("/simulations/{sim_id}/forecasts")
async def get_forecasts(sim_id: str) -> dict:
    rt = _get_runtime_or_404(sim_id)
    return rt.agent_orchestrator.latest_forecasts or {
        "tick": rt.clock.tick,
        "horizon_seconds": 300,
        "weather_confidence": None,
        "solar_forecast_kw": 0.0,
        "solar_confidence": None,
        "zones": [],
    }
