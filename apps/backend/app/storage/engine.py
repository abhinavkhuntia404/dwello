from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BatteryState:
    asset_id: str
    zone_id: str
    capacity_kwh: float
    max_charge_kw: float
    max_discharge_kw: float
    soc: float = 0.55
    soc_min: float = 0.10
    soc_max: float = 0.95
    charge_efficiency: float = 0.94
    discharge_efficiency: float = 0.94
    available: bool = True
    power_kw: float = 0.0  # + charging, - discharging
    throughput_kwh: float = 0.0
    degradation_estimate_pct: float = 0.0

    @property
    def energy_kwh(self) -> float:
        return self.soc * self.capacity_kwh


class BatteryEngine:
    """Energy-conserving battery storage simulation engine."""

    def __init__(self, batteries: list[BatteryState]) -> None:
        self.batteries: dict[str, BatteryState] = {
            b.asset_id: b for b in batteries
        }

    def step_battery(
        self,
        asset_id: str,
        requested_power_kw: float,
        dt_seconds: float,
        available: bool = True,
    ) -> BatteryState:
        """
        Execute requested charge (>0) or discharge (<0) power for dt_seconds,
        strictly enforcing SOC boundaries, power ratings, and energy conservation.
        """
        bat = self.batteries[asset_id]
        bat.available = available
        if not available or dt_seconds <= 0 or bat.capacity_kwh <= 0:
            bat.power_kw = 0.0
            return bat

        dt_hours = dt_seconds / 3600.0
        min_energy = bat.soc_min * bat.capacity_kwh
        max_energy = bat.soc_max * bat.capacity_kwh
        current_energy = bat.energy_kwh

        if requested_power_kw > 0:
            # Charging
            p_req = min(requested_power_kw, bat.max_charge_kw)
            headroom_kwh = max(0.0, max_energy - current_energy)
            max_grid_charge_kw = headroom_kwh / (dt_hours * bat.charge_efficiency)
            actual_p = min(p_req, max_grid_charge_kw)
            delta_stored_kwh = actual_p * dt_hours * bat.charge_efficiency
            new_energy = min(max_energy, current_energy + delta_stored_kwh)
            bat.power_kw = round(actual_p, 3)
            bat.throughput_kwh += delta_stored_kwh
        elif requested_power_kw < 0:
            # Discharging
            p_req = min(abs(requested_power_kw), bat.max_discharge_kw)
            usable_kwh = max(0.0, current_energy - min_energy)
            max_grid_discharge_kw = (usable_kwh * bat.discharge_efficiency) / dt_hours
            actual_p = min(p_req, max_grid_discharge_kw)
            delta_drawn_kwh = (actual_p * dt_hours) / bat.discharge_efficiency
            new_energy = max(min_energy, current_energy - delta_drawn_kwh)
            bat.power_kw = round(-actual_p, 3)
            bat.throughput_kwh += delta_drawn_kwh
        else:
            new_energy = current_energy
            bat.power_kw = 0.0

        bat.soc = round(new_energy / bat.capacity_kwh, 6)
        # Simple cycle-based degradation estimate (model estimate: 0.002% per full cycle)
        equivalent_cycles = bat.throughput_kwh / (2.0 * bat.capacity_kwh)
        bat.degradation_estimate_pct = round(equivalent_cycles * 0.02, 5)
        return bat

    def snapshot_state(self) -> dict[str, dict]:
        return {
            bid: {
                "soc": b.soc,
                "available": b.available,
                "power_kw": b.power_kw,
                "throughput_kwh": b.throughput_kwh,
                "degradation_estimate_pct": b.degradation_estimate_pct,
            }
            for bid, b in self.batteries.items()
        }

    def restore_state(self, state: dict[str, dict]) -> None:
        for bid, data in state.items():
            if bid in self.batteries:
                b = self.batteries[bid]
                b.soc = float(data["soc"])
                b.available = bool(data["available"])
                b.power_kw = float(data["power_kw"])
                b.throughput_kwh = float(data["throughput_kwh"])
                b.degradation_estimate_pct = float(data["degradation_estimate_pct"])
