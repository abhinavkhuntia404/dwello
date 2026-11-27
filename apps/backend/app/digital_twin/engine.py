from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import networkx as nx

from app.city.builder import AssetSpec, ZoneSpec
from app.demand.engine import DemandEngine
from app.grid.engine import ZONE_BUS_MAP, ZONE_DER_BUS
from app.grid.ieee33_data import IEEE33_LINES, VN_KV


@dataclass
class TwinObservation:
    tick: int
    simulated_time: str
    zone_id: str
    zone_type: str
    observed_kw: float
    predicted_kw: float
    baseline_kw: float
    residual_kw: float
    temperature_c: float
    humidity_percent: float


@dataclass
class ZoneBehaviouralParams:
    zone_id: str
    zone_type: str
    scale_factor: float = 1.0
    bias_kw: float = 0.0
    temp_alpha: float = 0.22
    humidity_beta: float = 0.08


@dataclass
class TwinModelVersion:
    version_number: int
    model_type: str  # "behavioural"
    zone_params: dict[str, dict[str, float]]
    validation_metrics: dict[str, Any]
    approved: bool
    reason: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class DigitalTwinEngine:
    """
    Actual graph-based Digital Twin separating:
      A. Physical Model (NetworkX graph of buses, lines, zones, and rated assets)
         -> Immutable to behavioural recalibration.
      B. Behavioural Model (Zone demand predictor, residual tracker, drift detector,
         and holdout-validated candidate recalibration with version rollback).
    """

    DRIFT_MAE_PCT_THRESHOLD = 0.08       # 8% of base demand
    DRIFT_BIAS_PCT_THRESHOLD = 0.06      # 6% persistent directional bias
    DRIFT_PERSISTENCE_TICKS = 8          # consecutive ticks of persistent error

    def __init__(self, zones: list[ZoneSpec], assets: list[AssetSpec]) -> None:
        self.zones: dict[str, ZoneSpec] = {z.id: z for z in zones}
        self.assets: dict[str, AssetSpec] = {a.id: a for a in assets}

        # A. Physical Model Graph (immutable topology & ratings)
        self.physical_graph = self._build_physical_graph(zones, assets)

        # B. Behavioural Model (versioned, adaptive)
        self.active_version: int = 1
        self.zone_params: dict[str, ZoneBehaviouralParams] = {
            z.id: ZoneBehaviouralParams(
                zone_id=z.id,
                zone_type=z.zone_type,
                scale_factor=1.0,
                bias_kw=0.0,
                temp_alpha=0.22 if z.zone_type != "industrial" else 0.10,
                humidity_beta=0.08,
            )
            for z in zones
        }
        self.observations: dict[str, deque[TwinObservation]] = {
            z.id: deque(maxlen=300) for z in zones
        }
        self.persistent_error_streak: dict[str, int] = {z.id: 0 for z in zones}
        self.drift_detected: dict[str, bool] = {z.id: False for z in zones}
        self.drift_reason: dict[str, str | None] = {z.id: None for z in zones}
        self.latest_predictions: dict[str, float] = {z.id: 0.0 for z in zones}

        self.versions: list[TwinModelVersion] = [
            TwinModelVersion(
                version_number=1,
                model_type="behavioural",
                zone_params=self._serialize_params(),
                validation_metrics={"status": "initial_baseline"},
                approved=True,
                reason="Initial calibrated behavioural baseline",
            )
        ]

    @staticmethod
    def _build_physical_graph(
        zones: list[ZoneSpec], assets: list[AssetSpec]
    ) -> nx.MultiDiGraph:
        g = nx.MultiDiGraph()
        # Buses
        for b in range(33):
            g.add_node(
                f"bus:{b}",
                node_type="substation" if b == 0 else "bus",
                bus_id=b,
                vn_kv=VN_KV,
            )
        # Feeder lines
        for line_id, fb, tb, r_ohm, x_ohm, max_i_ka in IEEE33_LINES:
            g.add_edge(
                f"bus:{fb}",
                f"bus:{tb}",
                edge_type="line",
                line_id=line_id,
                r_ohm=r_ohm,
                x_ohm=x_ohm,
                max_i_ka=max_i_ka,
            )
        # Zones & zone-to-bus mappings
        for z in zones:
            g.add_node(
                f"zone:{z.id}",
                node_type="zone",
                zone_id=z.id,
                zone_type=z.zone_type,
                name=z.name,
                max_capacity_kw=z.max_capacity_kw,
            )
            for b in ZONE_BUS_MAP.get(z.zone_type, []):
                g.add_edge(f"bus:{b}", f"zone:{z.id}", edge_type="serves_zone")
        # Assets & asset-to-zone/bus bindings
        for a in assets:
            g.add_node(
                f"asset:{a.id}",
                node_type="asset",
                asset_id=a.id,
                asset_type=a.asset_type,
                capacity_kw=a.capacity_kw,
                capacity_kwh=a.capacity_kwh,
            )
            g.add_edge(f"zone:{a.zone_id}", f"asset:{a.id}", edge_type="contains_asset")
            zone_obj = next((z for z in zones if z.id == a.zone_id), None)
            if zone_obj and zone_obj.zone_type in ZONE_DER_BUS:
                der_bus = ZONE_DER_BUS[zone_obj.zone_type]
                g.add_edge(f"bus:{der_bus}", f"asset:{a.id}", edge_type="electrically_coupled")
        return g

    def _serialize_params(self) -> dict[str, dict[str, float]]:
        return {
            zid: {
                "scale_factor": round(p.scale_factor, 5),
                "bias_kw": round(p.bias_kw, 3),
                "temp_alpha": p.temp_alpha,
                "humidity_beta": p.humidity_beta,
            }
            for zid, p in self.zone_params.items()
        }

    @staticmethod
    def _predict_with_params(
        zone: ZoneSpec,
        params: ZoneBehaviouralParams,
        sim_time: datetime,
        temperature_c: float,
        humidity_percent: float,
    ) -> tuple[float, float]:
        """Return (predicted_kw, unscaled_diurnal_weather_baseline_kw)."""
        diurnal = DemandEngine._diurnal_factor(zone.zone_type, sim_time)
        f_t = max(0.0, temperature_c - 24.0) / 10.0
        g_h = max(0.0, humidity_percent - 60.0) / 40.0
        weather_mult = 1.0 + params.temp_alpha * f_t + params.humidity_beta * g_h
        baseline_kw = zone.base_demand_kw * diurnal * weather_mult
        pred = max(0.0, baseline_kw * params.scale_factor + params.bias_kw)
        return round(pred, 3), round(baseline_kw, 3)

    def predict_before_observe(
        self,
        sim_time: datetime,
        temperature_c: float,
        humidity_percent: float,
    ) -> dict[str, float]:
        """Produce twin predictions for all zones before observing actuals."""
        preds: dict[str, float] = {}
        for zid, zone in self.zones.items():
            pred_kw, _ = self._predict_with_params(
                zone, self.zone_params[zid], sim_time, temperature_c, humidity_percent
            )
            preds[zid] = pred_kw
        self.latest_predictions = preds
        return preds

    def observe(
        self,
        tick: int,
        sim_time: datetime,
        observed_zone_kw: dict[str, float],
        temperature_c: float,
        humidity_percent: float,
    ) -> dict[str, Any]:
        """
        Receive ground-truth simulation observations, compute residual errors,
        update rolling error metrics, and run behavioural drift detection.
        """
        for zid, zone in self.zones.items():
            obs_kw = float(observed_zone_kw.get(zid, 0.0))
            params = self.zone_params[zid]
            pred_kw, baseline_kw = self._predict_with_params(
                zone, params, sim_time, temperature_c, humidity_percent
            )
            residual_kw = round(obs_kw - pred_kw, 3)
            self.observations[zid].append(
                TwinObservation(
                    tick=tick,
                    simulated_time=sim_time.isoformat(),
                    zone_id=zid,
                    zone_type=zone.zone_type,
                    observed_kw=obs_kw,
                    predicted_kw=pred_kw,
                    baseline_kw=baseline_kw,
                    residual_kw=residual_kw,
                    temperature_c=temperature_c,
                    humidity_percent=humidity_percent,
                )
            )

            # Drift detection on recent window
            abs_err_pct = abs(residual_kw) / max(1.0, zone.base_demand_kw)
            if abs_err_pct > self.DRIFT_MAE_PCT_THRESHOLD:
                self.persistent_error_streak[zid] += 1
            else:
                self.persistent_error_streak[zid] = max(
                    0, self.persistent_error_streak[zid] - 1
                )

            recent = list(self.observations[zid])[-15:]
            if len(recent) >= 10:
                mean_bias = sum(o.residual_kw for o in recent) / len(recent)
                mae = sum(abs(o.residual_kw) for o in recent) / len(recent)
                bias_pct = abs(mean_bias) / max(1.0, zone.base_demand_kw)
                mae_pct = mae / max(1.0, zone.base_demand_kw)
                if (
                    self.persistent_error_streak[zid] >= self.DRIFT_PERSISTENCE_TICKS
                    or bias_pct > self.DRIFT_BIAS_PCT_THRESHOLD
                    or mae_pct > self.DRIFT_MAE_PCT_THRESHOLD
                ):
                    self.drift_detected[zid] = True
                    self.drift_reason[zid] = (
                        f"Persistent residual error: MAE={mae:.1f} kW ({mae_pct*100:.1f}%), "
                        f"bias={mean_bias:+.1f} kW"
                    )
                else:
                    self.drift_detected[zid] = False
                    self.drift_reason[zid] = None

        return self.get_state()

    @staticmethod
    def _eval_metrics(
        obs_list: list[TwinObservation], scale: float, bias: float
    ) -> tuple[float, float, float]:
        if not obs_list:
            return 0.0, 0.0, 0.0
        errors = [
            o.observed_kw - max(0.0, o.baseline_kw * scale + bias) for o in obs_list
        ]
        mae = sum(abs(e) for e in errors) / len(errors)
        rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
        mean_bias = sum(errors) / len(errors)
        return round(mae, 3), round(rmse, 3), round(mean_bias, 3)

    def calibrate(self, min_improvement_ratio: float = 0.95) -> TwinModelVersion:
        """
        Train candidate behavioural calibration on 70% historical observations
        and validate on 30% chronological holdout data. Promotes only if holdout
        metrics improve; otherwise rejects and preserves current model.
        """
        next_ver = self.versions[-1].version_number + 1
        candidate_params: dict[str, ZoneBehaviouralParams] = {}
        zone_metrics: dict[str, Any] = {}
        any_improved = False
        all_valid = True
        reject_reasons: list[str] = []

        for zid, zone in self.zones.items():
            cur_p = self.zone_params[zid]
            obs = list(self.observations[zid])
            if len(obs) < 12:
                all_valid = False
                reject_reasons.append(
                    f"{zone.name}: insufficient observations ({len(obs)} < 12)"
                )
                candidate_params[zid] = cur_p
                continue

            split = int(len(obs) * 0.7)
            train = obs[:split]
            holdout = obs[split:]

            # Fit candidate scale_factor = mean(obs) / mean(baseline) on training split
            mean_obs = sum(o.observed_kw for o in train) / len(train)
            mean_base = sum(o.baseline_kw for o in train) / len(train)
            cand_scale = mean_obs / max(1.0, mean_base)
            # Bounded physical plausibility check for behavioural scale
            if cand_scale < 0.4 or cand_scale > 2.5:
                all_valid = False
                reject_reasons.append(
                    f"{zone.name}: candidate scale {cand_scale:.3f} outside [0.4, 2.5]"
                )
                candidate_params[zid] = cur_p
                continue

            cand_bias = 0.0
            cur_mae, cur_rmse, _ = self._eval_metrics(
                holdout, cur_p.scale_factor, cur_p.bias_kw
            )
            cand_mae, cand_rmse, cand_bias_err = self._eval_metrics(
                holdout, cand_scale, cand_bias
            )

            zone_metrics[zid] = {
                "zone_name": zone.name,
                "train_samples": len(train),
                "holdout_samples": len(holdout),
                "current_holdout_rmse": cur_rmse,
                "candidate_holdout_rmse": cand_rmse,
                "current_holdout_mae": cur_mae,
                "candidate_holdout_mae": cand_mae,
                "candidate_bias": cand_bias_err,
            }

            if cand_rmse < cur_rmse * min_improvement_ratio and cand_mae <= cur_mae:
                any_improved = True
                candidate_params[zid] = ZoneBehaviouralParams(
                    zone_id=zid,
                    zone_type=zone.zone_type,
                    scale_factor=cand_scale,
                    bias_kw=cand_bias,
                    temp_alpha=cur_p.temp_alpha,
                    humidity_beta=cur_p.humidity_beta,
                )
            else:
                candidate_params[zid] = cur_p

        approved = all_valid and any_improved
        if approved:
            self.zone_params = candidate_params
            self.active_version = next_ver
            for zid in self.zones:
                self.drift_detected[zid] = False
                self.drift_reason[zid] = None
                self.persistent_error_streak[zid] = 0
            reason = "Candidate passed holdout validation and was promoted"
        else:
            if not reject_reasons:
                reason = "Candidate did not improve holdout RMSE by required 5% margin"
            else:
                reason = "; ".join(reject_reasons)

        version_record = TwinModelVersion(
            version_number=next_ver,
            model_type="behavioural",
            zone_params={
                zid: {
                    "scale_factor": round(p.scale_factor, 5),
                    "bias_kw": round(p.bias_kw, 3),
                    "temp_alpha": p.temp_alpha,
                    "humidity_beta": p.humidity_beta,
                }
                for zid, p in candidate_params.items()
            },
            validation_metrics=zone_metrics,
            approved=approved,
            reason=reason,
        )
        self.versions.append(version_record)
        return version_record

    def rollback(self, version_number: int) -> TwinModelVersion:
        target = next(
            (v for v in self.versions if v.version_number == version_number and v.approved),
            None,
        )
        if target is None:
            raise KeyError(f"Approved version {version_number} not found")
        for zid, pdata in target.zone_params.items():
            if zid in self.zone_params:
                self.zone_params[zid].scale_factor = float(pdata["scale_factor"])
                self.zone_params[zid].bias_kw = float(pdata["bias_kw"])
        self.active_version = target.version_number
        return target

    def get_zone_metrics(self, zid: str) -> dict[str, Any]:
        obs = list(self.observations[zid])
        zone = self.zones[zid]
        params = self.zone_params[zid]
        if not obs:
            return {
                "zone_id": zid,
                "zone_name": zone.name,
                "zone_type": zone.zone_type,
                "sample_count": 0,
                "observed_kw": 0.0,
                "predicted_kw": 0.0,
                "residual_kw": 0.0,
                "mae_kw": 0.0,
                "rmse_kw": 0.0,
                "uncertainty_95_kw": 0.0,
                "scale_factor": params.scale_factor,
                "drift_detected": False,
                "drift_reason": None,
                "recent_series": [],
            }

        recent = obs[-60:]
        mae = sum(abs(o.residual_kw) for o in recent) / len(recent)
        rmse = math.sqrt(sum(o.residual_kw ** 2 for o in recent) / len(recent))
        last = recent[-1]
        return {
            "zone_id": zid,
            "zone_name": zone.name,
            "zone_type": zone.zone_type,
            "sample_count": len(obs),
            "observed_kw": last.observed_kw,
            "predicted_kw": last.predicted_kw,
            "residual_kw": last.residual_kw,
            "mae_kw": round(mae, 3),
            "rmse_kw": round(rmse, 3),
            "uncertainty_95_kw": round(1.96 * rmse, 3),
            "scale_factor": round(params.scale_factor, 4),
            "drift_detected": self.drift_detected[zid],
            "drift_reason": self.drift_reason[zid],
            "recent_series": [
                {
                    "tick": o.tick,
                    "observed_kw": o.observed_kw,
                    "predicted_kw": o.predicted_kw,
                    "residual_kw": o.residual_kw,
                }
                for o in recent
            ],
        }

    def get_state(self) -> dict[str, Any]:
        return {
            "active_version": self.active_version,
            "physical_model": {
                "node_count": self.physical_graph.number_of_nodes(),
                "edge_count": self.physical_graph.number_of_edges(),
                "immutable_to_behavioural_calibration": True,
                "zone_bus_map": ZONE_BUS_MAP,
                "zone_der_bus": ZONE_DER_BUS,
            },
            "any_drift_detected": any(self.drift_detected.values()),
            "zones": [self.get_zone_metrics(zid) for zid in self.zones],
        }
