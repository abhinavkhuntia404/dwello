from __future__ import annotations

import uuid
from collections import deque
from typing import Any

from app.city.builder import ZoneSpec
from app.grid.engine import GridEngine, GridPowerFlowResult
from app.optimization.engine import (
    ControlDecisionRecord,
    GridOptimizer,
    OptimizationProposal,
)
from app.storage.engine import BatteryState


class AutomationController:
    """
    Executes the 4-mode autonomous grid control loop:
      - AUTONOMOUS: optimize -> validate AC power flow -> execute or fallback
      - MANUAL: optimize -> validate -> queue pending_approval until operator approves
      - OBSERVE_ONLY: record observation, execute zero control actions
      - EMERGENCY_SIMULATION: evaluate & execute validated emergency fallback
    """

    def __init__(self, controller_type: str = "multi_agent") -> None:
        self.controller_type = controller_type  # baseline | centralized | multi_agent
        self.optimizer = GridOptimizer()
        self.decisions: deque[ControlDecisionRecord] = deque(maxlen=500)
        self.pending_proposals: dict[str, OptimizationProposal] = {}
        self.rejected_count: int = 0
        self.fallback_count: int = 0
        self.accepted_count: int = 0

    def evaluate_tick(
        self,
        tick: int,
        operating_mode: str,
        zones: list[ZoneSpec],
        zone_demand_kw: dict[str, float],
        zone_solar_kw: dict[str, float],
        batteries: list[BatteryState],
        zone_flex_ev_kw: dict[str, float],
        grid_engine: GridEngine,
        before_grid: GridPowerFlowResult,
        dt_seconds: float,
    ) -> tuple[OptimizationProposal | None, ControlDecisionRecord]:
        before_state = {
            "total_demand_kw": round(sum(zone_demand_kw.values()), 2),
            "total_solar_kw": round(sum(zone_solar_kw.values()), 2),
            "min_voltage_pu": before_grid.min_voltage_pu,
            "max_line_loading_pct": before_grid.max_line_loading_pct,
            "violations": len(before_grid.voltage_violations)
            + len(before_grid.thermal_violations),
        }
        triggering_obs = {
            "tick": tick,
            "zone_demand_kw": {k: round(v, 2) for k, v in zone_demand_kw.items()},
            "zone_solar_kw": {k: round(v, 2) for k, v in zone_solar_kw.items()},
        }
        constraints = [
            "power_balance",
            "battery_soc_limits",
            "battery_power_limits",
            "ev_availability",
            "voltage_limits_0.95_1.05_pu",
            "line_thermal_limits_100_pct",
        ]

        if operating_mode == "OBSERVE_ONLY" or self.controller_type == "baseline":
            rec = ControlDecisionRecord(
                decision_id=str(uuid.uuid4()),
                tick=tick,
                proposed_by=self.controller_type,
                controller_type=self.controller_type,
                operating_mode=operating_mode,
                triggering_observation=triggering_obs,
                proposal={"battery_setpoints_kw": {}, "ev_flex_curtail_kw": {}},
                objective_value=round(sum(zone_demand_kw.values()), 3),
                constraints_checked=constraints,
                validation_status="observe_only",
                rejection_reason=None,
                fallback_used=False,
                before_state=before_state,
                after_state=before_state,
            )
            self.decisions.append(rec)
            return None, rec

        if operating_mode == "EMERGENCY_SIMULATION":
            prop = self.optimizer.emergency_fallback_proposal(
                zones, batteries, zone_flex_ev_kw
            )
        else:
            prop = self.optimizer.solve_lp(
                controller_type=self.controller_type,
                zones=zones,
                zone_demand_kw=zone_demand_kw,
                zone_solar_kw=zone_solar_kw,
                batteries=batteries,
                zone_flex_ev_kw=zone_flex_ev_kw,
                dt_seconds=dt_seconds,
            )

        # Validate candidate proposal against IEEE 33-bus AC power flow
        demand_by_type = {
            z.zone_type: max(
                0.0, zone_demand_kw[z.id] - prop.ev_flex_curtail_kw.get(z.id, 0.0)
            )
            for z in zones
        }
        der_by_type = {
            z.zone_type: (zone_solar_kw[z.id] - prop.solar_curtail_kw.get(z.id, 0.0))
            - prop.battery_setpoints_kw.get(z.id, 0.0)
            for z in zones
        }

        feasible, reasons, after_grid = grid_engine.validate_schedule(
            zone_demand_kw=demand_by_type,
            zone_der_kw=der_by_type,
        )

        decision_id = str(uuid.uuid4())
        proposal_dict = {
            "solver_used": prop.solver_used,
            "battery_setpoints_kw": prop.battery_setpoints_kw,
            "ev_flex_curtail_kw": prop.ev_flex_curtail_kw,
            "solar_curtail_kw": prop.solar_curtail_kw,
            "notes": prop.notes,
        }

        if not feasible:
            self.rejected_count += 1
            rejection_reason = "; ".join(reasons)
            # Attempt validated safe fallback
            fb = self.optimizer.emergency_fallback_proposal(
                zones, batteries, zone_flex_ev_kw
            )
            fb_dem = {
                z.zone_type: max(
                    0.0, zone_demand_kw[z.id] - fb.ev_flex_curtail_kw.get(z.id, 0.0)
                )
                for z in zones
            }
            fb_der = {
                z.zone_type: zone_solar_kw[z.id] - fb.battery_setpoints_kw.get(z.id, 0.0)
                for z in zones
            }
            fb_ok, _, fb_grid = grid_engine.validate_schedule(fb_dem, fb_der)
            self.fallback_count += 1
            rec = ControlDecisionRecord(
                decision_id=decision_id,
                tick=tick,
                proposed_by=self.controller_type,
                controller_type=self.controller_type,
                operating_mode=operating_mode,
                triggering_observation=triggering_obs,
                proposal=proposal_dict,
                objective_value=prop.objective_value,
                constraints_checked=constraints,
                validation_status="fallback_executed" if fb_ok else "rejected",
                rejection_reason=rejection_reason,
                fallback_used=fb_ok,
                before_state=before_state,
                after_state={
                    "min_voltage_pu": fb_grid.min_voltage_pu if fb_ok else before_grid.min_voltage_pu,
                    "max_line_loading_pct": fb_grid.max_line_loading_pct if fb_ok else before_grid.max_line_loading_pct,
                    "violations": (
                        len(fb_grid.voltage_violations) + len(fb_grid.thermal_violations)
                        if fb_ok
                        else before_state["violations"]
                    ),
                },
            )
            self.decisions.append(rec)
            return (fb if (fb_ok and operating_mode != "MANUAL") else None), rec

        after_state = {
            "min_voltage_pu": after_grid.min_voltage_pu,
            "max_line_loading_pct": after_grid.max_line_loading_pct,
            "violations": len(after_grid.voltage_violations)
            + len(after_grid.thermal_violations),
        }

        if operating_mode == "MANUAL":
            self.pending_proposals[decision_id] = prop
            rec = ControlDecisionRecord(
                decision_id=decision_id,
                tick=tick,
                proposed_by=self.controller_type,
                controller_type=self.controller_type,
                operating_mode=operating_mode,
                triggering_observation=triggering_obs,
                proposal=proposal_dict,
                objective_value=prop.objective_value,
                constraints_checked=constraints,
                validation_status="pending_approval",
                rejection_reason=None,
                fallback_used=False,
                before_state=before_state,
                after_state=after_state,
            )
            self.decisions.append(rec)
            return None, rec

        # AUTONOMOUS or EMERGENCY_SIMULATION validated -> execute
        self.accepted_count += 1
        status = (
            "fallback_executed"
            if operating_mode == "EMERGENCY_SIMULATION"
            else "accepted"
        )
        if operating_mode == "EMERGENCY_SIMULATION":
            self.fallback_count += 1
        rec = ControlDecisionRecord(
            decision_id=decision_id,
            tick=tick,
            proposed_by=self.controller_type,
            controller_type=self.controller_type,
            operating_mode=operating_mode,
            triggering_observation=triggering_obs,
            proposal=proposal_dict,
            objective_value=prop.objective_value,
            constraints_checked=constraints,
            validation_status=status,
            rejection_reason=None,
            fallback_used=(operating_mode == "EMERGENCY_SIMULATION"),
            before_state=before_state,
            after_state=after_state,
        )
        self.decisions.append(rec)
        return prop, rec

    def approve_decision(self, decision_id: str) -> OptimizationProposal:
        if decision_id not in self.pending_proposals:
            raise KeyError(f"Pending decision {decision_id} not found")
        prop = self.pending_proposals.pop(decision_id)
        for rec in self.decisions:
            if rec.decision_id == decision_id:
                rec.validation_status = "accepted"
                self.accepted_count += 1
                break
        return prop

    def get_status(self, operating_mode: str) -> dict[str, Any]:
        return {
            "operating_mode": operating_mode,
            "controller_type": self.controller_type,
            "accepted_count": self.accepted_count,
            "rejected_count": self.rejected_count,
            "fallback_count": self.fallback_count,
            "pending_approval_count": len(self.pending_proposals),
            "total_decisions": len(self.decisions),
        }
