from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field


@dataclass
class EVSession:
    session_id: str
    zone_id: str
    arrival_tick: int
    departure_tick: int
    energy_required_kwh: float
    charger_rating_kw: float
    priority: str = "normal"  # high | normal | flexible
    flexible: bool = True
    energy_delivered_kwh: float = 0.0
    current_power_kw: float = 0.0

    @property
    def remaining_kwh(self) -> float:
        return max(0.0, self.energy_required_kwh - self.energy_delivered_kwh)

    def is_active_at(self, tick: int) -> bool:
        return (
            self.arrival_tick <= tick < self.departure_tick
            and self.remaining_kwh > 1e-6
        )


@dataclass
class EVHubState:
    asset_id: str
    zone_id: str
    max_hub_kw: float
    sessions: list[EVSession] = field(default_factory=list)
    total_power_kw: float = 0.0


class EVEngine:
    """Simulates EV fleet arrival/departure windows and energy-conserving charging."""

    def __init__(self, hubs: list[EVHubState]) -> None:
        self.hubs: dict[str, EVHubState] = {h.asset_id: h for h in hubs}

    def seed_initial_sessions(self, rng: random.Random) -> None:
        for hub in self.hubs.values():
            hub.sessions.clear()
            for i in range(4):
                arrival = rng.randint(0, 20)
                duration = rng.randint(120, 600)
                req_kwh = round(rng.uniform(12.0, 38.0), 2)
                hub.sessions.append(
                    EVSession(
                        session_id=str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{hub.asset_id}:{i}")),
                        zone_id=hub.zone_id,
                        arrival_tick=arrival,
                        departure_tick=arrival + duration,
                        energy_required_kwh=req_kwh,
                        charger_rating_kw=min(22.0, hub.max_hub_kw / 5.0),
                        priority="flexible" if i % 2 == 0 else "normal",
                        flexible=(i % 2 == 0),
                    )
                )

    def step_hub(
        self,
        asset_id: str,
        tick: int,
        dt_seconds: float,
        rng: random.Random,
        surge_factor: float = 0.0,
        flex_curtail_factor: float = 0.0,
    ) -> EVHubState:
        hub = self.hubs[asset_id]
        dt_hours = dt_seconds / 3600.0

        # Deterministically spawn occasional new arrivals
        spawn_prob = 0.04 + 0.12 * surge_factor
        if len([s for s in hub.sessions if s.is_active_at(tick)]) < 15 and rng.random() < spawn_prob:
            duration = rng.randint(180, 900)
            hub.sessions.append(
                EVSession(
                    session_id=f"ev-{tick}-{rng.randint(1000, 9999)}",
                    zone_id=hub.zone_id,
                    arrival_tick=tick,
                    departure_tick=tick + duration,
                    energy_required_kwh=round(rng.uniform(10.0, 45.0), 2),
                    charger_rating_kw=22.0,
                    priority="high" if surge_factor > 0.2 else "flexible",
                    flexible=(surge_factor <= 0.2),
                )
            )

        total_kw = 0.0
        remaining_hub_kw = hub.max_hub_kw

        for s in hub.sessions:
            if not s.is_active_at(tick):
                s.current_power_kw = 0.0
                continue

            scale = (1.0 - flex_curtail_factor) if s.flexible else 1.0
            desired_kw = s.charger_rating_kw * max(0.0, min(1.0, scale))
            # Respect remaining energy requirement
            max_by_energy = s.remaining_kwh / dt_hours if dt_hours > 0 else 0.0
            actual_kw = min(desired_kw, max_by_energy, remaining_hub_kw)
            delivered = actual_kw * dt_hours

            s.current_power_kw = round(actual_kw, 3)
            s.energy_delivered_kwh = round(s.energy_delivered_kwh + delivered, 5)
            remaining_hub_kw = max(0.0, remaining_hub_kw - actual_kw)
            total_kw += actual_kw

        hub.total_power_kw = round(total_kw, 3)
        return hub
