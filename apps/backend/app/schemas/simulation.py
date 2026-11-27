from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class ZoneCreateConfig(BaseModel):
    name: str
    type: str = Field(..., pattern="^(residential|commercial|industrial)$")


class SimulationCreateRequest(BaseModel):
    name: str = "Bengaluru Urban Energy Test"
    seed: int = 20261127
    tick_duration_ms: int = Field(default=1000, ge=100, le=60000)
    speed_multiplier: int = 1
    operating_mode: str = Field(
        default="OBSERVE_ONLY",
        pattern="^(AUTONOMOUS|MANUAL|OBSERVE_ONLY|EMERGENCY_SIMULATION)$",
    )
    enable_solar: bool = True
    enable_batteries: bool = True
    enable_ev: bool = True


class SpeedUpdateRequest(BaseModel):
    speed_multiplier: int


class OperatingModeRequest(BaseModel):
    mode: str = Field(
        ..., pattern="^(AUTONOMOUS|MANUAL|OBSERVE_ONLY|EMERGENCY_SIMULATION)$"
    )


class CheckpointCreateRequest(BaseModel):
    label: str | None = None


class CheckpointRestoreRequest(BaseModel):
    checkpoint_id: str


class EventCreateRequest(BaseModel):
    event_type: str
    affected_zone_id: str | None = None
    severity: float = Field(default=0.35, ge=0.0, le=2.0)
    start_tick: int | None = None
    duration_ticks: int = Field(default=60, ge=1, le=86400)
    source: str = "user"
    parameters: dict[str, Any] = Field(default_factory=dict)


class ZoneStateResponse(BaseModel):
    id: str
    name: str
    zone_type: str
    latitude: float
    longitude: float
    base_demand_kw: float
    max_capacity_kw: float
    population_or_occupancy: int
    current_demand_kw: float
    baseline_kw: float
    stochastic_kw: float
    event_kw: float
    provenance: str


class AssetResponse(BaseModel):
    id: str
    zone_id: str
    name: str
    asset_type: str
    capacity_kw: float
    capacity_kwh: float | None = None
    parameters: dict[str, Any]
    status: str
    provenance: str


class EventResponse(BaseModel):
    id: str
    event_type: str
    affected_zone_id: str | None
    severity: float
    start_tick: int
    duration_ticks: int
    end_tick: int
    source: str
    status: str
    parameters: dict[str, Any]
    created_at: datetime


class TickTelemetryPoint(BaseModel):
    tick: int
    simulated_time: datetime
    total_demand_kw: float
    total_solar_kw: float = 0.0
    net_import_kw: float = 0.0
    renewable_share_pct: float = 0.0
    avg_battery_soc: float = 0.0
    peak_demand_kw: float
    zone_demands_kw: dict[str, float]
    active_event_count: int
    grid_converged: bool = True
    min_voltage_pu: float = 1.0
    max_voltage_pu: float = 1.0
    max_line_loading_pct: float = 0.0
    total_losses_mw: float = 0.0
    violation_count: int = 0


class WeatherSnapshotResponse(BaseModel):
    timestamp_utc: datetime
    temperature_c: float
    humidity_percent: float
    cloud_cover_percent: float
    precipitation_mm: float
    wind_speed_ms: float
    shortwave_radiation_wm2: float
    source: str
    provenance: str


class SimulationResponse(BaseModel):
    id: str
    name: str
    seed: int
    status: str
    tick: int
    tick_duration_ms: int
    speed_multiplier: int
    operating_mode: str
    simulated_time: datetime
    behind_ms: float
    total_demand_kw: float
    total_solar_kw: float = 0.0
    total_battery_power_kw: float = 0.0
    net_import_kw: float = 0.0
    renewable_share_pct: float = 0.0
    avg_battery_soc: float = 0.0
    peak_demand_kw: float
    active_event_count: int
    current_weather: WeatherSnapshotResponse | None = None
    zones: list[ZoneStateResponse]
    active_events: list[EventResponse]
    recent_history: list[TickTelemetryPoint]


class CheckpointResponse(BaseModel):
    id: str
    simulation_id: str
    tick: int
    label: str | None
    created_at: datetime
