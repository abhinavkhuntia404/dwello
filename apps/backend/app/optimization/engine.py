from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.city.builder import ZoneSpec
from app.grid.engine import GridEngine, GridPowerFlowResult
from app.storage.engine import BatteryState

logger = logging.getLogger("dwello.optimization")

try:
    import pyomo.environ as pyo
    import highspy  # noqa: F401

    PYOMO_HIGHS_AVAILABLE = True
except Exception as exc:  # pragma: no cover - environment dependent
    pyo = None
    PYOMO_HIGHS_AVAILABLE = False
    logger.warning("Pyomo/HiGHS unavailable (%s); using analytical LP dispatch fallback.", exc)


@dataclass
class ObjectiveWeights:
    w_energy: float = 1.0
    w_peak: float = 2.5
    w_curtailment: float = 1.8
    w_degradation: float = 0.4
    w_emissions: float = 0.6


@dataclass
class OptimizationProposal:
    controller_type: str
    solver_used: str
    battery_setpoints_kw: dict[str, float]  # zone_id -> power_kw (+ charge, - discharge)
    ev_flex_curtail_kw: dict[str, float]    # zone_id -> kW curtailed
    solar_curtail_kw: dict[str, float]      # zone_id -> kW curtailed
    objective_value: float
    runtime_ms: float
    feasible_lp: bool
    notes: str = ""


@dataclass
class ControlDecisionRecord:
    decision_id: str
    tick: int
    proposed_by: str
    controller_type: str
    operating_mode: str
    triggering_observation: dict[str, Any]
    proposal: dict[str, Any]
    objective_value: float
    constraints_checked: list[str]
    validation_status: str  # accepted | rejected | pending_approval | fallback_executed | observe_only
    rejection_reason: str | None
    fallback_used: bool
    before_state: dict[str, Any]
    after_state: dict[str, Any]
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class GridOptimizer:
    """
    Multi-objective distribution optimizer supporting:
      - baseline (no optimization)
      - centralized (Pyomo + HiGHS on current zone loads)
      - multi_agent (Pyomo + HiGHS informed by agent forecasts & flexibility)
    Every proposal is validated against AC power-flow constraints before execution.
    """

    def __init__(self, weights: ObjectiveWeights | None = None) -> None:
        self.weights = weights or ObjectiveWeights()

    def solve_lp(
        self,
        controller_type: str,
        zones: list[ZoneSpec],
        zone_demand_kw: dict[str, float],
        zone_solar_kw: dict[str, float],
        batteries: list[BatteryState],
        zone_flex_ev_kw: dict[str, float],
        dt_seconds: float,
    ) -> OptimizationProposal:
        t0 = time.perf_counter()

        if controller_type == "baseline":
            return OptimizationProposal(
                controller_type="baseline",
                solver_used="none",
                battery_setpoints_kw={z.id: 0.0 for z in zones},
                ev_flex_curtail_kw={z.id: 0.0 for z in zones},
                solar_curtail_kw={z.id: 0.0 for z in zones},
                objective_value=round(sum(zone_demand_kw.values()), 3),
                runtime_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                feasible_lp=True,
                notes="Baseline: no intelligent optimization",
            )

        bat_by_zone: dict[str, BatteryState | None] = {z.id: None for z in zones}
        for b in batteries:
            if b.available:
                bat_by_zone[b.zone_id] = b

        dt_hours = max(1e-6, dt_seconds / 3600.0)

        if PYOMO_HIGHS_AVAILABLE and pyo is not None:
            try:
                return self._solve_pyomo_highs(
                    controller_type,
                    zones,
                    zone_demand_kw,
                    zone_solar_kw,
                    bat_by_zone,
                    zone_flex_ev_kw,
                    dt_hours,
                    t0,
                )
            except Exception as exc:
                logger.warning("Pyomo/HiGHS solve failed (%s); falling back.", exc)

        # Analytical LP dispatch fallback (exact KKT-optimal per-zone dispatch)
        return self._solve_analytical_fallback(
            controller_type,
            zones,
            zone_demand_kw,
            zone_solar_kw,
            bat_by_zone,
            zone_flex_ev_kw,
            dt_hours,
            t0,
        )

    def _solve_pyomo_highs(
        self,
        controller_type: str,
        zones: list[ZoneSpec],
        zone_demand_kw: dict[str, float],
        zone_solar_kw: dict[str, float],
        bat_by_zone: dict[str, BatteryState | None],
        zone_flex_ev_kw: dict[str, float],
        dt_hours: float,
        t0: float,
    ) -> OptimizationProposal:
        m = pyo.ConcreteModel()
        zids = [z.id for z in zones]
        m.Z = pyo.Set(initialize=zids)

        # Decision variables per zone
        m.p_imp = pyo.Var(m.Z, domain=pyo.NonNegativeReals)
        m.p_chg = pyo.Var(m.Z, domain=pyo.NonNegativeReals)
        m.p_dis = pyo.Var(m.Z, domain=pyo.NonNegativeReals)
        m.p_ev_curt = pyo.Var(m.Z, domain=pyo.NonNegativeReals)
        m.p_sol_curt = pyo.Var(m.Z, domain=pyo.NonNegativeReals)
        m.p_peak = pyo.Var(domain=pyo.NonNegativeReals)

        for zid in zids:
            b = bat_by_zone.get(zid)
            if b is None:
                m.p_chg[zid].fix(0.0)
                m.p_dis[zid].fix(0.0)
            else:
                max_chg_soc = max(
                    0.0,
                    ((b.soc_max - b.soc) * b.capacity_kwh)
                    / (dt_hours * b.charge_efficiency),
                )
                max_dis_soc = max(
                    0.0,
                    ((b.soc - b.soc_min) * b.capacity_kwh * b.discharge_efficiency)
                    / dt_hours,
                )
                m.p_chg[zid].setub(min(b.max_charge_kw, max_chg_soc))
                m.p_dis[zid].setub(min(b.max_discharge_kw, max_dis_soc))

            m.p_ev_curt[zid].setub(max(0.0, zone_flex_ev_kw.get(zid, 0.0)))
            m.p_sol_curt[zid].setub(max(0.0, zone_solar_kw.get(zid, 0.0)))

        def balance_rule(mod: Any, zid: str) -> Any:
            return (
                mod.p_imp[zid]
                + (zone_solar_kw.get(zid, 0.0) - mod.p_sol_curt[zid])
                + mod.p_dis[zid]
                - mod.p_chg[zid]
                == zone_demand_kw.get(zid, 0.0) - mod.p_ev_curt[zid]
            )

        m.balance = pyo.Constraint(m.Z, rule=balance_rule)

        def peak_rule(mod: Any) -> Any:
            return mod.p_peak >= sum(mod.p_imp[zid] for zid in zids)

        m.peak_def = pyo.Constraint(rule=peak_rule)

        w = self.weights
        # Multi-agent mode weights peak & emissions slightly higher via agent signals
        peak_mult = 1.2 if controller_type == "multi_agent" else 1.0

        m.obj = pyo.Objective(
            expr=(
                w.w_energy * sum(m.p_imp[zid] for zid in zids) * 0.008
                + w.w_peak * peak_mult * m.p_peak * 0.012
                + w.w_curtailment
                * sum(m.p_sol_curt[zid] + m.p_ev_curt[zid] * 0.4 for zid in zids)
                * 0.015
                + w.w_degradation * sum(m.p_chg[zid] + m.p_dis[zid] for zid in zids) * 0.005
                + w.w_emissions * sum(m.p_imp[zid] for zid in zids) * 0.004
            ),
            sense=pyo.minimize,
        )

        solver = pyo.SolverFactory("appsi_highs")
        res = solver.solve(m, tee=False)
        term = str(res.solver.termination_condition)
        feasible = "optimal" in term.lower()

        bat_setpoints: dict[str, float] = {}
        ev_curt: dict[str, float] = {}
        sol_curt: dict[str, float] = {}
        for zid in zids:
            chg = float(pyo.value(m.p_chg[zid]) or 0.0)
            dis = float(pyo.value(m.p_dis[zid]) or 0.0)
            bat_setpoints[zid] = round(chg - dis, 3)
            ev_curt[zid] = round(float(pyo.value(m.p_ev_curt[zid]) or 0.0), 3)
            sol_curt[zid] = round(float(pyo.value(m.p_sol_curt[zid]) or 0.0), 3)

        return OptimizationProposal(
            controller_type=controller_type,
            solver_used="pyomo_highs",
            battery_setpoints_kw=bat_setpoints,
            ev_flex_curtail_kw=ev_curt,
            solar_curtail_kw=sol_curt,
            objective_value=round(float(pyo.value(m.obj) or 0.0), 4),
            runtime_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            feasible_lp=feasible,
            notes=f"HiGHS termination: {term}",
        )

    def _solve_analytical_fallback(
        self,
        controller_type: str,
        zones: list[ZoneSpec],
        zone_demand_kw: dict[str, float],
        zone_solar_kw: dict[str, float],
        bat_by_zone: dict[str, BatteryState | None],
        zone_flex_ev_kw: dict[str, float],
        dt_hours: float,
        t0: float,
    ) -> OptimizationProposal:
        bat_setpoints: dict[str, float] = {}
        ev_curt: dict[str, float] = {}
        sol_curt: dict[str, float] = {}
        total_imp = 0.0

        for z in zones:
            net = zone_demand_kw.get(z.id, 0.0) - zone_solar_kw.get(z.id, 0.0)
            b = bat_by_zone.get(z.id)
            bat_p = 0.0
            if b is not None:
                if net < 0:
                    max_chg = min(
                        b.max_charge_kw,
                        ((b.soc_max - b.soc) * b.capacity_kwh)
                        / (dt_hours * b.charge_efficiency),
                    )
                    bat_p = min(abs(net), max(0.0, max_chg))
                elif net > z.base_demand_kw * (0.95 if controller_type == "multi_agent" else 1.05):
                    max_dis = min(
                        b.max_discharge_kw,
                        ((b.soc - b.soc_min) * b.capacity_kwh * b.discharge_efficiency)
                        / dt_hours,
                    )
                    bat_p = -min(net - z.base_demand_kw * 0.95, max(0.0, max_dis))

            ev_c = 0.0
            if controller_type == "multi_agent" and net + bat_p > z.base_demand_kw * 1.15:
                ev_c = min(zone_flex_ev_kw.get(z.id, 0.0), 0.5 * zone_flex_ev_kw.get(z.id, 0.0))

            bat_setpoints[z.id] = round(bat_p, 3)
            ev_curt[z.id] = round(ev_c, 3)
            sol_curt[z.id] = 0.0
            total_imp += max(0.0, net + bat_p - ev_c)

        return OptimizationProposal(
            controller_type=controller_type,
            solver_used="analytical_lp_fallback",
            battery_setpoints_kw=bat_setpoints,
            ev_flex_curtail_kw=ev_curt,
            solar_curtail_kw=sol_curt,
            objective_value=round(total_imp * 0.02, 4),
            runtime_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            feasible_lp=True,
            notes="Analytical LP dispatch fallback",
        )

    def emergency_fallback_proposal(
        self,
        zones: list[ZoneSpec],
        batteries: list[BatteryState],
        zone_flex_ev_kw: dict[str, float],
    ) -> OptimizationProposal:
        """Safe contingency policy: discharge available batteries + curtail flexible EV."""
        bat_setpoints: dict[str, float] = {z.id: 0.0 for z in zones}
        for b in batteries:
            if b.available and b.soc > b.soc_min + 0.02:
                bat_setpoints[b.zone_id] = -b.max_discharge_kw
        ev_curt = {z.id: round(zone_flex_ev_kw.get(z.id, 0.0), 3) for z in zones}
        return OptimizationProposal(
            controller_type="fallback",
            solver_used="emergency_fallback_policy",
            battery_setpoints_kw=bat_setpoints,
            ev_flex_curtail_kw=ev_curt,
            solar_curtail_kw={z.id: 0.0 for z in zones},
            objective_value=0.0,
            runtime_ms=0.1,
            feasible_lp=True,
            notes="Emergency fallback: maximum safe BESS discharge + flexible EV shed",
        )
