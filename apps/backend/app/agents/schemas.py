from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, model_validator


class AgentId(str, Enum):
    WEATHER = "weather_agent"
    DEMAND = "demand_agent"
    SOLAR = "solar_agent"
    BEHAVIOUR = "behaviour_agent"
    EV = "ev_agent"
    STORAGE = "storage_agent"
    GRID_HEALTH = "grid_health_agent"
    OPTIMIZATION = "optimization_agent"
    SUPERVISOR = "supervisor_agent"


class AgentMessageType(str, Enum):
    OBSERVATION = "observation"
    FORECAST = "forecast"
    DRIFT_ALERT = "drift_alert"
    PROPOSAL = "proposal"
    CONSTRAINT_WARNING = "constraint_warning"
    SCHEDULE = "schedule"
    DECISION_RECORD = "decision_record"
    FAILURE = "failure"


class AgentMessage(BaseModel):
    """Structured, strictly typed agent-to-agent message."""

    message_id: str
    simulation_id: str
    tick: int = Field(ge=0)
    sender: AgentId
    recipient: AgentId
    message_type: AgentMessageType
    payload: dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def validate_payload_fields(self) -> "AgentMessage":
        if "confidence" in self.payload:
            conf = float(self.payload["confidence"])
            if not (0.0 <= conf <= 1.0):
                raise ValueError(f"confidence must be in [0.0, 1.0], got {conf}")
        if self.message_type == AgentMessageType.FORECAST:
            if "forecast_horizon_seconds" not in self.payload:
                raise ValueError("FORECAST message must include forecast_horizon_seconds")
        return self


class AgentStatusInfo(BaseModel):
    agent_id: AgentId
    role: str
    status: str  # active | degraded | failed
    last_tick: int
    last_confidence: float | None = None
    messages_sent: int = 0
    failure_count: int = 0
    last_error: str | None = None
