from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app.research.engine import ExperimentEventSpec, research_service

router = APIRouter(tags=["research"])


class ExperimentEventIn(BaseModel):
    event_type: str
    severity: float = Field(default=0.4, ge=0.0, le=2.0)
    start_tick: int = Field(default=5, ge=0)
    duration_ticks: int = Field(default=20, ge=1)
    zone_type: str | None = None


class ExperimentCompareRequest(BaseModel):
    name: str = "Grid Stress Test"
    seed: int = 20261127
    duration_ticks: int = Field(default=30, ge=5, le=600)
    scenario_name: str = "heatwave_solar_drop_ev_surge"
    events: list[ExperimentEventIn] = Field(
        default_factory=lambda: [
            ExperimentEventIn(
                event_type="temperature_increase",
                severity=0.8,
                start_tick=5,
                duration_ticks=20,
            ),
            ExperimentEventIn(
                event_type="solar_drop",
                severity=0.4,
                start_tick=5,
                duration_ticks=20,
            ),
            ExperimentEventIn(
                event_type="ev_surge",
                severity=0.6,
                start_tick=5,
                duration_ticks=20,
            ),
        ]
    )


def _serialize_exp(exp) -> dict:
    return {
        "experiment_id": exp.experiment_id,
        "name": exp.name,
        "seed": exp.seed,
        "duration_ticks": exp.duration_ticks,
        "scenario_name": exp.scenario_name,
        "events": exp.events,
        "controllers": exp.controllers,
        "created_at": exp.created_at.isoformat(),
    }


@router.post("/experiments/compare", status_code=201)
async def compare_controllers(req: ExperimentCompareRequest) -> dict:
    specs = [
        ExperimentEventSpec(
            event_type=e.event_type,
            severity=e.severity,
            start_tick=e.start_tick,
            duration_ticks=e.duration_ticks,
            zone_type=e.zone_type,
        )
        for e in req.events
    ]
    exp = await research_service.run_comparison(
        name=req.name,
        seed=req.seed,
        duration_ticks=req.duration_ticks,
        scenario_name=req.scenario_name,
        events=specs,
    )
    return _serialize_exp(exp)


@router.get("/experiments")
async def list_experiments() -> list[dict]:
    return [
        _serialize_exp(e)
        for e in reversed(list(research_service.experiments.values()))
    ]


@router.get("/experiments/{exp_id}")
async def get_experiment(exp_id: str) -> dict:
    exp = research_service.experiments.get(exp_id)
    if exp is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return _serialize_exp(exp)


@router.get("/experiments/{exp_id}/export")
async def export_experiment(
    exp_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
):
    exp = research_service.experiments.get(exp_id)
    if exp is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    if format == "csv":
        return PlainTextResponse(
            content=research_service.export_csv(exp),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="dwello-exp-{exp_id}.csv"'
            },
        )
    return _serialize_exp(exp)
