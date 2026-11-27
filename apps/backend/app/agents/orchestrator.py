from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
from typing import Any

from app.agents.schemas import AgentId, AgentMessage, AgentMessageType, AgentStatusInfo
from app.city.builder import ZoneSpec
from app.digital_twin.engine import DigitalTwinEngine
from app.ev.engine import EVEngine
from app.grid.engine import GridPowerFlowResult
from app.renewable.engine import SolarEngine
from app.storage.engine import BatteryEngine
from app.weather.engine import WeatherPoint


AGENT_ROLES: dict[AgentId, str] = {
    AgentId.WEATHER: "Environmental forecast & irradiance estimation",
    AgentId.DEMAND: "Zone demand forecasting with twin residual calibration",
    AgentId.SOLAR: "Distributed PV generation forecasting",
    AgentId.BEHAVIOUR: "Behavioural drift detection & calibration trigger",
    AgentId.EV: "EV fleet flexibility & charging window coordination",
    AgentId.STORAGE: "BESS state-of-charge & power envelope proposals",
    AgentId.GRID_HEALTH: "AC power-flow constraint & violation monitoring",
    AgentId.OPTIMIZATION: "Multi-resource schedule synthesis",
    AgentId.SUPERVISOR: "Agent coordination, failure auditing & decision log",
}


class AgentOrchestrator:
    """
    Coordinates the 9 specialized DWELLO intelligence agents on each tick
    using strictly typed AgentMessage envelopes and calibrated confidence scores.
    """

    def __init__(self, simulation_id: str) -> None:
        self.simulation_id = simulation_id
        self._msg_seq = 0
        self.messages: deque[AgentMessage] = deque(maxlen=500)
        self.latest_forecasts: dict[str, Any] = {}
        self.statuses: dict[AgentId, AgentStatusInfo] = {
            aid: AgentStatusInfo(
                agent_id=aid,
                role=role,
                status="active",
                last_tick=0,
            )
            for aid, role in AGENT_ROLES.items()
        }

    def _emit(
        self,
        tick: int,
        sender: AgentId,
        recipient: AgentId,
        message_type: AgentMessageType,
        payload: dict[str, Any],
        sim_time: datetime,
    ) -> AgentMessage:
        self._msg_seq += 1
        msg = AgentMessage(
            message_id=f"msg-{self._msg_seq:06d}",
            simulation_id=self.simulation_id,
            tick=tick,
            sender=sender,
            recipient=recipient,
            message_type=message_type,
            payload=payload,
            timestamp=sim_time,
        )
        self.messages.append(msg)
        st = self.statuses[sender]
        st.last_tick = tick
        st.messages_sent += 1
        st.status = "active"
        if "confidence" in payload:
            st.last_confidence = float(payload["confidence"])
        return msg

    def _record_failure(self, agent_id: AgentId, tick: int, err: Exception) -> None:
        st = self.statuses[agent_id]
        st.status = "failed"
        st.failure_count += 1
        st.last_error = str(err)
        st.last_tick = tick

    def step(
        self,
        tick: int,
        sim_time: datetime,
        weather: WeatherPoint,
        zones: list[ZoneSpec],
        twin: DigitalTwinEngine,
        solar_engine: SolarEngine,
        battery_engine: BatteryEngine,
        ev_engine: EVEngine,
        grid_result: GridPowerFlowResult,
    ) -> dict[str, Any]:
        horizon_s = 300
        future_time = sim_time + timedelta(seconds=horizon_s)

        # 1. Weather Agent
        weather_conf = 0.94 if weather.source == "open_meteo" else 0.78
        if weather.provenance == "synthetic":
            weather_conf = round(weather_conf * 0.85, 3)
        self._emit(
            tick,
            AgentId.WEATHER,
            AgentId.DEMAND,
            AgentMessageType.FORECAST,
            {
                "temperature_c": weather.temperature_c,
                "cloud_cover_percent": weather.cloud_cover_percent,
                "shortwave_radiation_wm2": weather.shortwave_radiation_wm2,
                "source": weather.source,
                "confidence": weather_conf,
                "forecast_horizon_seconds": horizon_s,
            },
            sim_time,
        )

        # 2. Demand Agent (calibrated confidence from Digital Twin RMSE)
        demand_forecasts: list[dict[str, Any]] = []
        twin_preds = twin.predict_before_observe(
            future_time, weather.temperature_c, weather.humidity_percent
        )
        for z in zones:
            zm = twin.get_zone_metrics(z.id)
            rmse_ratio = zm["rmse_kw"] / max(1.0, z.base_demand_kw)
            conf = round(max(0.50, min(0.98, 1.0 - rmse_ratio * 2.0)), 3)
            pred_kw = twin_preds.get(z.id, z.base_demand_kw)
            demand_forecasts.append(
                {
                    "zone_id": z.id,
                    "zone_name": z.name,
                    "predicted_demand_kw": pred_kw,
                    "uncertainty_95_kw": zm["uncertainty_95_kw"],
                    "confidence": conf,
                }
            )
            self._emit(
                tick,
                AgentId.DEMAND,
                AgentId.OPTIMIZATION,
                AgentMessageType.FORECAST,
                {
                    "zone_id": z.id,
                    "predicted_demand_kw": pred_kw,
                    "confidence": conf,
                    "forecast_horizon_seconds": horizon_s,
                },
                sim_time,
            )

        # 3. Solar Agent
        total_solar_kw = sum(s.actual_kw for s in solar_engine.assets.values())
        solar_conf = round(
            max(0.55, min(0.96, 0.95 - 0.35 * (weather.cloud_cover_percent / 100.0))),
            3,
        )
        self._emit(
            tick,
            AgentId.SOLAR,
            AgentId.OPTIMIZATION,
            AgentMessageType.FORECAST,
            {
                "predicted_solar_kw": round(total_solar_kw, 2),
                "cloud_cover_percent": weather.cloud_cover_percent,
                "confidence": solar_conf,
                "forecast_horizon_seconds": horizon_s,
            },
            sim_time,
        )

        # 4. Behaviour Agent
        drifting_zones = [
            z.name for z in zones if twin.drift_detected.get(z.id, False)
        ]
        if drifting_zones:
            self._emit(
                tick,
                AgentId.BEHAVIOUR,
                AgentId.SUPERVISOR,
                AgentMessageType.DRIFT_ALERT,
                {
                    "drifting_zones": drifting_zones,
                    "confidence": 0.90,
                },
                sim_time,
            )
        else:
            self.statuses[AgentId.BEHAVIOUR].last_tick = tick
            self.statuses[AgentId.BEHAVIOUR].last_confidence = 0.95

        # 5. EV Agent
        flex_ev_kw = 0.0
        for hub in ev_engine.hubs.values():
            flex_ev_kw += sum(
                s.current_power_kw for s in hub.sessions if s.flexible
            )
        self._emit(
            tick,
            AgentId.EV,
            AgentId.OPTIMIZATION,
            AgentMessageType.PROPOSAL,
            {
                "flexible_ev_kw": round(flex_ev_kw, 2),
                "total_ev_kw": round(
                    sum(h.total_power_kw for h in ev_engine.hubs.values()), 2
                ),
                "confidence": 0.92,
            },
            sim_time,
        )

        # 6. Storage Agent
        avail_discharge_kw = 0.0
        avail_charge_kw = 0.0
        for bat in battery_engine.batteries.values():
            if not bat.available:
                continue
            if bat.soc > bat.soc_min + 0.02:
                avail_discharge_kw += bat.max_discharge_kw
            if bat.soc < bat.soc_max - 0.02:
                avail_charge_kw += bat.max_charge_kw
        self._emit(
            tick,
            AgentId.STORAGE,
            AgentId.OPTIMIZATION,
            AgentMessageType.PROPOSAL,
            {
                "max_discharge_kw": round(avail_discharge_kw, 2),
                "max_charge_kw": round(avail_charge_kw, 2),
                "confidence": 0.98,
            },
            sim_time,
        )

        # 7. Grid Health Agent
        viol_count = len(grid_result.voltage_violations) + len(
            grid_result.thermal_violations
        )
        if not grid_result.converged or viol_count > 0:
            self._emit(
                tick,
                AgentId.GRID_HEALTH,
                AgentId.SUPERVISOR,
                AgentMessageType.CONSTRAINT_WARNING,
                {
                    "converged": grid_result.converged,
                    "min_voltage_pu": grid_result.min_voltage_pu,
                    "max_line_loading_pct": grid_result.max_line_loading_pct,
                    "violation_count": viol_count,
                    "confidence": 1.0,
                },
                sim_time,
            )
        else:
            self.statuses[AgentId.GRID_HEALTH].last_tick = tick
            self.statuses[AgentId.GRID_HEALTH].last_confidence = 1.0

        # 8. Optimization Agent & 9. Supervisor Agent
        total_pred_demand = sum(d["predicted_demand_kw"] for d in demand_forecasts)
        net_forecast_kw = round(total_pred_demand - total_solar_kw, 2)
        self._emit(
            tick,
            AgentId.OPTIMIZATION,
            AgentId.SUPERVISOR,
            AgentMessageType.SCHEDULE,
            {
                "net_forecast_kw": net_forecast_kw,
                "available_discharge_kw": round(avail_discharge_kw, 2),
                "flexible_ev_kw": round(flex_ev_kw, 2),
                "confidence": round(min(weather_conf, solar_conf), 3),
            },
            sim_time,
        )
        self._emit(
            tick,
            AgentId.SUPERVISOR,
            AgentId.OPTIMIZATION,
            AgentMessageType.DECISION_RECORD,
            {
                "tick": tick,
                "drifting_zones": drifting_zones,
                "grid_violations": viol_count,
                "confidence": 1.0,
            },
            sim_time,
        )

        self.latest_forecasts = {
            "tick": tick,
            "horizon_seconds": horizon_s,
            "weather_confidence": weather_conf,
            "solar_forecast_kw": round(total_solar_kw, 2),
            "solar_confidence": solar_conf,
            "zones": demand_forecasts,
        }
        return self.latest_forecasts
