from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class EventType(str, Enum):
    DEMAND_SPIKE = "demand_spike"
    TEMPERATURE_INCREASE = "temperature_increase"
    CLOUD_COVER = "cloud_cover"
    SOLAR_DROP = "solar_drop"
    EV_SURGE = "ev_surge"
    BATTERY_UNAVAILABILITY = "battery_unavailability"
    OCCUPANCY_CHANGE = "occupancy_change"


class EventSource(str, Enum):
    USER = "user"
    SYNTHETIC_GENERATOR = "synthetic_generator"
    EXPERIMENT = "experiment"


class EventStatus(str, Enum):
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class SimulationEventItem:
    id: str
    event_type: EventType
    affected_zone_id: str | None  # None = citywide
    severity: float  # 0.0 to 2.0 (e.g. 0.35 = +35%)
    start_tick: int
    duration_ticks: int
    source: EventSource = EventSource.USER
    parameters: dict[str, Any] = field(default_factory=dict)
    status: EventStatus = EventStatus.SCHEDULED
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def end_tick(self) -> int:
        return self.start_tick + self.duration_ticks

    def update_status_for_tick(self, current_tick: int) -> EventStatus:
        if self.status == EventStatus.CANCELLED:
            return self.status
        if current_tick < self.start_tick:
            self.status = EventStatus.SCHEDULED
        elif current_tick < self.end_tick:
            self.status = EventStatus.ACTIVE
        else:
            self.status = EventStatus.COMPLETED
        return self.status


class ScenarioEventEngine:
    """Manages scheduled, active, completed, and cancelled simulation events."""

    def __init__(self) -> None:
        self.events: dict[str, SimulationEventItem] = {}

    def add_event(
        self,
        event_type: EventType,
        affected_zone_id: str | None,
        severity: float,
        start_tick: int,
        duration_ticks: int,
        current_tick: int,
        source: EventSource = EventSource.USER,
        parameters: dict[str, Any] | None = None,
    ) -> SimulationEventItem:
        if duration_ticks < 1:
            raise ValueError("duration_ticks must be >= 1")
        if severity < 0.0 or severity > 2.0:
            raise ValueError("severity must be between 0.0 and 2.0")

        item = SimulationEventItem(
            id=str(uuid.uuid4()),
            event_type=event_type,
            affected_zone_id=affected_zone_id,
            severity=severity,
            start_tick=start_tick,
            duration_ticks=duration_ticks,
            source=source,
            parameters=parameters or {},
        )
        item.update_status_for_tick(current_tick)
        self.events[item.id] = item
        return item

    def cancel_event(self, event_id: str) -> SimulationEventItem:
        if event_id not in self.events:
            raise KeyError(f"Event {event_id} not found")
        item = self.events[event_id]
        if item.status == EventStatus.COMPLETED:
            raise ValueError("Cannot cancel an already completed event")
        item.status = EventStatus.CANCELLED
        return item

    def active_events_at(self, tick: int) -> list[SimulationEventItem]:
        active: list[SimulationEventItem] = []
        for item in self.events.values():
            if item.update_status_for_tick(tick) == EventStatus.ACTIVE:
                active.append(item)
        return active

    def demand_modifier_kw(
        self, zone_id: str, base_demand_kw: float, tick: int
    ) -> float:
        """Compute additive demand disturbance E_z(t) in kW for a zone at tick."""
        delta = 0.0
        for item in self.active_events_at(tick):
            if item.affected_zone_id is not None and item.affected_zone_id != zone_id:
                continue
            if item.event_type == EventType.DEMAND_SPIKE:
                delta += base_demand_kw * item.severity
            elif item.event_type == EventType.EV_SURGE:
                delta += base_demand_kw * (0.45 * item.severity)
            elif item.event_type == EventType.TEMPERATURE_INCREASE:
                delta += base_demand_kw * (0.25 * item.severity)
            elif item.event_type == EventType.OCCUPANCY_CHANGE:
                sign = -1.0 if item.parameters.get("direction") == "decrease" else 1.0
                delta += sign * base_demand_kw * (0.30 * item.severity)
        return delta

    def weather_modifiers(self, tick: int) -> tuple[float, float, float]:
        """Return (temp_delta_c, cloud_boost_pct, solar_drop_factor) at tick."""
        temp_delta = 0.0
        cloud_boost = 0.0
        solar_drop = 0.0
        for item in self.active_events_at(tick):
            if item.event_type == EventType.TEMPERATURE_INCREASE:
                temp_delta += 8.0 * item.severity
            elif item.event_type == EventType.CLOUD_COVER:
                cloud_boost += 70.0 * item.severity
            elif item.event_type == EventType.SOLAR_DROP:
                solar_drop = max(solar_drop, min(0.95, item.severity))
        return temp_delta, min(100.0, cloud_boost), solar_drop

    def battery_unavailable(self, zone_id: str, tick: int) -> bool:
        for item in self.active_events_at(tick):
            if item.event_type == EventType.BATTERY_UNAVAILABILITY:
                if item.affected_zone_id is None or item.affected_zone_id == zone_id:
                    return True
        return False

    def ev_surge_factor(self, zone_id: str, tick: int) -> float:
        factor = 0.0
        for item in self.active_events_at(tick):
            if item.event_type == EventType.EV_SURGE:
                if item.affected_zone_id is None or item.affected_zone_id == zone_id:
                    factor += item.severity
        return min(1.5, factor)

    def snapshot_state(self) -> list[dict[str, Any]]:
        return [
            {
                "id": e.id,
                "event_type": e.event_type.value,
                "affected_zone_id": e.affected_zone_id,
                "severity": e.severity,
                "start_tick": e.start_tick,
                "duration_ticks": e.duration_ticks,
                "source": e.source.value,
                "parameters": e.parameters,
                "status": e.status.value,
                "created_at": e.created_at.isoformat(),
            }
            for e in self.events.values()
        ]

    def restore_state(self, items: list[dict[str, Any]]) -> None:
        self.events.clear()
        for raw in items:
            item = SimulationEventItem(
                id=raw["id"],
                event_type=EventType(raw["event_type"]),
                affected_zone_id=raw.get("affected_zone_id"),
                severity=float(raw["severity"]),
                start_tick=int(raw["start_tick"]),
                duration_ticks=int(raw["duration_ticks"]),
                source=EventSource(raw.get("source", "user")),
                parameters=raw.get("parameters", {}),
                status=EventStatus(raw["status"]),
                created_at=datetime.fromisoformat(raw["created_at"]),
            )
            self.events[item.id] = item
