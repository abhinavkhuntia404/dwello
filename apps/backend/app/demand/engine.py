from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ZoneDemandConfig:
    """Configurable demand parameters for an urban zone."""

    zone_id: str
    zone_type: str  # residential | commercial | industrial
    base_kw: float
    max_capacity_kw: float
    ar_rho: float = 0.92
    ar_sigma_kw: float = 18.0


@dataclass
class ZoneDemandReading:
    zone_id: str
    zone_type: str
    baseline_kw: float
    stochastic_kw: float
    event_kw: float
    total_kw: float
    provenance: str = "synthetic"


class DemandEngine:
    """
    Computes zone-level demand:
        D_z(t) = B_z(t) + epsilon_z(t) + E_z(t)
    where epsilon_{t+1} = rho * epsilon_t + sigma * xi_t is an AR(1) process.
    """

    def __init__(self, zone_configs: list[ZoneDemandConfig]) -> None:
        self.configs: dict[str, ZoneDemandConfig] = {
            cfg.zone_id: cfg for cfg in zone_configs
        }
        self.epsilon: dict[str, float] = {cfg.zone_id: 0.0 for cfg in zone_configs}

    @staticmethod
    def _diurnal_factor(zone_type: str, sim_time: datetime) -> float:
        hour = sim_time.hour + sim_time.minute / 60.0 + sim_time.second / 3600.0
        is_weekend = sim_time.weekday() >= 5

        if zone_type == "residential":
            # Morning bump (~8:00) and stronger evening peak (~19:30)
            morning = 0.25 * math.exp(-((hour - 8.0) ** 2) / 6.0)
            evening = 0.55 * math.exp(-((hour - 19.5) ** 2) / 8.0)
            weekend_shift = 1.08 if is_weekend else 1.0
            return (0.55 + morning + evening) * weekend_shift

        if zone_type == "commercial":
            # Business hours plateau (9:00 - 18:30), lower on weekends
            day_curve = math.exp(-((hour - 13.75) ** 2) / 18.0)
            weekend_scale = 0.58 if is_weekend else 1.0
            return (0.35 + 0.80 * day_curve) * weekend_scale

        if zone_type == "industrial":
            # High daytime/shift baseline with moderate evening taper
            shift_curve = 0.18 * math.sin((hour - 6.0) * math.pi / 12.0)
            weekend_scale = 0.82 if is_weekend else 1.0
            return max(0.55, (0.85 + shift_curve) * weekend_scale)

        return 1.0

    def step_zone(
        self,
        zone_id: str,
        sim_time: datetime,
        rng: random.Random,
        event_delta_kw: float = 0.0,
        temperature_c: float | None = None,
        humidity_percent: float | None = None,
        ev_load_kw: float = 0.0,
    ) -> ZoneDemandReading:
        cfg = self.configs[zone_id]
        base_diurnal = cfg.base_kw * self._diurnal_factor(cfg.zone_type, sim_time)

        # Weather-sensitive cooling demand: D_weather = D_base * (1 + alpha*f(T) + beta*g(H))
        weather_mult = 1.0
        if temperature_c is not None and humidity_percent is not None:
            f_t = max(0.0, temperature_c - 24.0) / 10.0
            g_h = max(0.0, humidity_percent - 60.0) / 40.0
            alpha = 0.22 if cfg.zone_type != "industrial" else 0.10
            beta = 0.08
            weather_mult = 1.0 + alpha * f_t + beta * g_h

        baseline_kw = base_diurnal * weather_mult

        # AR(1): epsilon_{t+1} = rho * epsilon_t + sigma * xi_t
        prev_eps = self.epsilon.get(zone_id, 0.0)
        xi = rng.gauss(0.0, 1.0)
        next_eps = cfg.ar_rho * prev_eps + cfg.ar_sigma_kw * xi
        # Bound stochastic deviation to +/- 25% of base_kw for physical plausibility
        max_eps = 0.25 * cfg.base_kw
        next_eps = max(-max_eps, min(max_eps, next_eps))
        self.epsilon[zone_id] = next_eps

        raw_total = baseline_kw + next_eps + event_delta_kw + ev_load_kw
        total_kw = max(0.0, min(cfg.max_capacity_kw, raw_total))

        return ZoneDemandReading(
            zone_id=zone_id,
            zone_type=cfg.zone_type,
            baseline_kw=round(baseline_kw, 3),
            stochastic_kw=round(next_eps, 3),
            event_kw=round(event_delta_kw, 3),
            total_kw=round(total_kw, 3),
            provenance="synthetic",
        )

    def snapshot_state(self) -> dict[str, float]:
        return dict(self.epsilon)

    def restore_state(self, state: dict[str, float]) -> None:
        for zone_id, val in state.items():
            if zone_id in self.epsilon:
                self.epsilon[zone_id] = float(val)
