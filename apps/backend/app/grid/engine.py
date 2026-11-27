from __future__ import annotations

import cmath
import copy
import logging
import math
from dataclasses import dataclass, field
from typing import Any

from app.grid.ieee33_data import IEEE33_BASE_LOADS, IEEE33_LINES, VN_KV

logger = logging.getLogger("dwello.grid")

try:
    import pandapower as pp
    import pandapower.networks as pn

    PANDAPOWER_AVAILABLE = True
except Exception as exc:  # pragma: no cover - environment dependent
    pp = None
    pn = None
    PANDAPOWER_AVAILABLE = False
    logger.warning(
        "pandapower unavailable (%s); using Backward/Forward Sweep AC power-flow solver.",
        exc,
    )


ZONE_BUS_MAP: dict[str, list[int]] = {
    "residential": list(range(1, 12)),   # Buses 1..11
    "commercial": list(range(12, 22)),   # Buses 12..21
    "industrial": list(range(22, 33)),   # Buses 22..32
}

ZONE_DER_BUS: dict[str, int] = {
    "residential": 6,
    "commercial": 17,
    "industrial": 25,
}


@dataclass
class GridPowerFlowResult:
    converged: bool
    provenance: str  # calculated_power_flow_pandapower | calculated_power_flow_bfs | failed_power_flow
    ext_grid_import_mw: float
    total_load_mw: float
    total_gen_mw: float
    total_losses_mw: float
    min_voltage_pu: float
    max_voltage_pu: float
    max_line_loading_pct: float
    voltage_violations: list[dict[str, Any]] = field(default_factory=list)
    thermal_violations: list[dict[str, Any]] = field(default_factory=list)
    buses: list[dict[str, Any]] = field(default_factory=list)
    lines: list[dict[str, Any]] = field(default_factory=list)


class GridEngine:
    """
    IEEE 33-bus distribution feeder model.
    Uses pandapower Newton-Raphson AC power flow when available, and falls back to
    an exact Backward/Forward Sweep (BFS) radial AC power-flow solver otherwise.
    """

    V_MIN_PU = 0.95
    V_MAX_PU = 1.05
    LINE_WARN_PCT = 85.0
    LINE_LIMIT_PCT = 100.0

    def __init__(self, zone_id_by_type: dict[str, str]) -> None:
        self.zone_id_by_type = zone_id_by_type
        self.latest_result: GridPowerFlowResult | None = None
        self.use_pandapower = PANDAPOWER_AVAILABLE
        self._base_bus_p_mw: dict[int, float] = {
            bus: p_kw / 1000.0 for bus, (p_kw, _) in IEEE33_BASE_LOADS.items()
        }

        if self.use_pandapower and pp is not None and pn is not None:
            self.net = pn.case33bw()
            self._zone_sgen_idx: dict[str, int] = {}
            for ztype, bus_idx in ZONE_DER_BUS.items():
                sgen_idx = pp.create_sgen(
                    self.net,
                    bus=bus_idx,
                    p_mw=0.0,
                    q_mvar=0.0,
                    name=f"{ztype}_der",
                )
                self._zone_sgen_idx[ztype] = int(sgen_idx)
            if "max_i_ka" in self.net.line.columns:
                self.net.line["max_i_ka"] = self.net.line["max_i_ka"].fillna(0.4)
        else:
            self.net = None
            self._zone_sgen_idx = {}

    @staticmethod
    def _bus_zone_type(bus_idx: int) -> str:
        if bus_idx == 0:
            return "substation"
        for ztype, buses in ZONE_BUS_MAP.items():
            if bus_idx in buses:
                return ztype
        return "other"

    def _compute_bus_injections_mw(
        self,
        zone_demand_kw: dict[str, float],
        zone_der_kw: dict[str, float],
    ) -> tuple[dict[int, float], dict[int, float], dict[int, float]]:
        """Return (bus_load_p_mw, bus_load_q_mvar, bus_der_p_mw)."""
        bus_p: dict[int, float] = {}
        bus_q: dict[int, float] = {}
        for ztype, bus_list in ZONE_BUS_MAP.items():
            target_mw = max(0.0, zone_demand_kw.get(ztype, 0.0)) / 1000.0
            base_sum = sum(self._base_bus_p_mw.get(b, 0.0) for b in bus_list)
            for b in bus_list:
                weight = (
                    self._base_bus_p_mw.get(b, 0.0) / base_sum
                    if base_sum > 0
                    else 1.0 / len(bus_list)
                )
                p_mw = target_mw * weight
                bus_p[b] = p_mw
                bus_q[b] = p_mw * 0.328  # ~0.95 lagging PF

        bus_der: dict[int, float] = {}
        for ztype, bus_idx in ZONE_DER_BUS.items():
            bus_der[bus_idx] = zone_der_kw.get(ztype, 0.0) / 1000.0

        return bus_p, bus_q, bus_der

    def _solve_bfs(
        self,
        zone_demand_kw: dict[str, float],
        zone_der_kw: dict[str, float],
        max_iter: int = 30,
        tol: float = 1e-6,
    ) -> GridPowerFlowResult:
        """
        Backward/Forward Sweep (BFS) radial AC distribution power flow
        on the 33-bus, 12.66 kV network.
        """
        bus_p, bus_q, bus_der = self._compute_bus_injections_mw(
            zone_demand_kw, zone_der_kw
        )
        n_buses = 33
        v_base_kv = VN_KV
        v_ln_base_kv = v_base_kv / math.sqrt(3.0)

        # Build tree children order from root bus 0
        children: dict[int, list[tuple[int, int, float, float, float]]] = {
            i: [] for i in range(n_buses)
        }
        for line_id, fb, tb, r_ohm, x_ohm, max_i_ka in IEEE33_LINES:
            children[fb].append((line_id, tb, r_ohm, x_ohm, max_i_ka))

        bfs_order: list[int] = [0]
        queue = [0]
        while queue:
            u = queue.pop(0)
            for _, v, _, _, _ in children[u]:
                bfs_order.append(v)
                queue.append(v)

        # Initialize all bus phase-to-neutral voltages in kV (1.0 p.u. at 0 deg)
        v_bus = {i: complex(v_ln_base_kv, 0.0) for i in range(n_buses)}
        branch_i: dict[int, complex] = {line[0]: 0j for line in IEEE33_LINES}

        converged = False
        for _ in range(max_iter):
            v_prev = dict(v_bus)

            # 1. Node load currents (3-phase balanced: S_3ph = 3 * V_ln * conj(I))
            i_node: dict[int, complex] = {0: 0j}
            for b in range(1, n_buses):
                p_net_mw = bus_p.get(b, 0.0) - bus_der.get(b, 0.0)
                q_net_mvar = bus_q.get(b, 0.0)
                # S in MVA; I in kA = conj(S_MVA / (3 * V_ln_kV))
                s_mva = complex(p_net_mw, q_net_mvar)
                i_node[b] = (s_mva / (3.0 * v_bus[b])).conjugate()

            # 2. Backward sweep: sum branch currents from leaves to root
            subtree_i = dict(i_node)
            for u in reversed(bfs_order):
                for line_id, v, _, _, _ in children[u]:
                    branch_i[line_id] = subtree_i[v]
                    subtree_i[u] += subtree_i[v]

            # 3. Forward sweep: update voltages from root to leaves
            for u in bfs_order:
                for line_id, v, r_ohm, x_ohm, _ in children[u]:
                    z_ohm = complex(r_ohm, x_ohm)
                    # V_kv = V_u_kv - I_kA * Z_ohm (since kA * ohm = kV)
                    v_bus[v] = v_bus[u] - branch_i[line_id] * z_ohm

            max_diff = max(abs(v_bus[i] - v_prev[i]) for i in range(n_buses))
            if max_diff < tol:
                converged = True
                break

        if not converged:
            return GridPowerFlowResult(
                converged=False,
                provenance="failed_power_flow",
                ext_grid_import_mw=0.0,
                total_load_mw=0.0,
                total_gen_mw=0.0,
                total_losses_mw=0.0,
                min_voltage_pu=0.0,
                max_voltage_pu=0.0,
                max_line_loading_pct=0.0,
            )

        buses_out: list[dict[str, Any]] = []
        voltage_violations: list[dict[str, Any]] = []
        for b in range(n_buses):
            vm_pu = abs(v_bus[b]) / v_ln_base_kv
            va_deg = math.degrees(cmath.phase(v_bus[b]))
            p_mw = bus_p.get(b, 0.0) - bus_der.get(b, 0.0)
            ztype = self._bus_zone_type(b)
            is_viol = vm_pu < self.V_MIN_PU or vm_pu > self.V_MAX_PU
            is_warn = not is_viol and (vm_pu < 0.965 or vm_pu > 1.035)
            status = "violation" if is_viol else "warning" if is_warn else "healthy"
            buses_out.append(
                {
                    "bus_id": b,
                    "name": f"Bus {b}",
                    "vn_kv": VN_KV,
                    "vm_pu": round(vm_pu, 4),
                    "va_degree": round(va_deg, 3),
                    "p_mw": round(p_mw, 4),
                    "zone_type": ztype,
                    "zone_id": self.zone_id_by_type.get(ztype),
                    "status": status,
                }
            )
            if is_viol:
                voltage_violations.append(
                    {
                        "bus_id": b,
                        "vm_pu": round(vm_pu, 4),
                        "limit_min_pu": self.V_MIN_PU,
                        "limit_max_pu": self.V_MAX_PU,
                    }
                )

        lines_out: list[dict[str, Any]] = []
        thermal_violations: list[dict[str, Any]] = []
        total_losses_mw = 0.0
        for line_id, fb, tb, r_ohm, _, max_i_ka in IEEE33_LINES:
            i_mag_ka = abs(branch_i[line_id])
            loading = (i_mag_ka / max_i_ka) * 100.0 if max_i_ka > 0 else 0.0
            # 3-phase losses in MW: 3 * |I_kA|^2 * R_ohm
            pl_mw = 3.0 * (i_mag_ka ** 2) * r_ohm
            total_losses_mw += pl_mw
            s_from_mva = 3.0 * v_bus[fb] * branch_i[line_id].conjugate()
            s_to_mva = -3.0 * v_bus[tb] * branch_i[line_id].conjugate()
            is_viol = loading > self.LINE_LIMIT_PCT
            is_warn = not is_viol and loading >= self.LINE_WARN_PCT
            status = "violation" if is_viol else "warning" if is_warn else "healthy"
            lines_out.append(
                {
                    "line_id": line_id,
                    "from_bus": fb,
                    "to_bus": tb,
                    "loading_percent": round(loading, 2),
                    "p_from_mw": round(s_from_mva.real, 4),
                    "p_to_mw": round(s_to_mva.real, 4),
                    "pl_mw": round(pl_mw, 5),
                    "in_service": True,
                    "status": status,
                }
            )
            if is_viol:
                thermal_violations.append(
                    {
                        "line_id": line_id,
                        "loading_percent": round(loading, 2),
                        "limit_percent": self.LINE_LIMIT_PCT,
                    }
                )

        total_load_mw = sum(bus_p.values())
        total_gen_mw = sum(bus_der.values())
        ext_import_mw = total_load_mw - total_gen_mw + total_losses_mw

        return GridPowerFlowResult(
            converged=True,
            provenance="calculated_power_flow_bfs",
            ext_grid_import_mw=round(ext_import_mw, 4),
            total_load_mw=round(total_load_mw, 4),
            total_gen_mw=round(total_gen_mw, 4),
            total_losses_mw=round(total_losses_mw, 5),
            min_voltage_pu=round(min(b["vm_pu"] for b in buses_out), 4),
            max_voltage_pu=round(max(b["vm_pu"] for b in buses_out), 4),
            max_line_loading_pct=round(
                max(l["loading_percent"] for l in lines_out), 2
            ),
            voltage_violations=voltage_violations,
            thermal_violations=thermal_violations,
            buses=buses_out,
            lines=lines_out,
        )

    def _run_pandapower(
        self,
        net: Any,
        zone_demand_kw: dict[str, float],
        zone_der_kw: dict[str, float],
    ) -> GridPowerFlowResult:
        bus_p, bus_q, bus_der = self._compute_bus_injections_mw(
            zone_demand_kw, zone_der_kw
        )
        for idx, row in net.load.iterrows():
            bus = int(row["bus"])
            if bus in bus_p:
                net.load.at[idx, "p_mw"] = bus_p[bus]
                net.load.at[idx, "q_mvar"] = bus_q[bus]
        for ztype, sgen_idx in self._zone_sgen_idx.items():
            bus_idx = ZONE_DER_BUS[ztype]
            net.sgen.at[sgen_idx, "p_mw"] = bus_der.get(bus_idx, 0.0)

        pp.runpp(net, algorithm="nr", numba=False)
        if not bool(net.converged):
            return GridPowerFlowResult(
                converged=False,
                provenance="failed_power_flow",
                ext_grid_import_mw=0.0,
                total_load_mw=0.0,
                total_gen_mw=0.0,
                total_losses_mw=0.0,
                min_voltage_pu=0.0,
                max_voltage_pu=0.0,
                max_line_loading_pct=0.0,
            )

        buses: list[dict[str, Any]] = []
        voltage_violations: list[dict[str, Any]] = []
        for bus_idx in net.bus.index:
            vm_pu = float(net.res_bus.at[bus_idx, "vm_pu"])
            va_deg = float(net.res_bus.at[bus_idx, "va_degree"])
            p_mw = float(net.res_bus.at[bus_idx, "p_mw"])
            vn_kv = float(net.bus.at[bus_idx, "vn_kv"])
            ztype = self._bus_zone_type(int(bus_idx))
            is_viol = vm_pu < self.V_MIN_PU or vm_pu > self.V_MAX_PU
            is_warn = not is_viol and (vm_pu < 0.965 or vm_pu > 1.035)
            status = "violation" if is_viol else "warning" if is_warn else "healthy"
            buses.append(
                {
                    "bus_id": int(bus_idx),
                    "name": f"Bus {int(bus_idx)}",
                    "vn_kv": vn_kv,
                    "vm_pu": round(vm_pu, 4),
                    "va_degree": round(va_deg, 3),
                    "p_mw": round(p_mw, 4),
                    "zone_type": ztype,
                    "zone_id": self.zone_id_by_type.get(ztype),
                    "status": status,
                }
            )
            if is_viol:
                voltage_violations.append(
                    {
                        "bus_id": int(bus_idx),
                        "vm_pu": round(vm_pu, 4),
                        "limit_min_pu": self.V_MIN_PU,
                        "limit_max_pu": self.V_MAX_PU,
                    }
                )

        lines: list[dict[str, Any]] = []
        thermal_violations: list[dict[str, Any]] = []
        for line_idx in net.line.index:
            in_service = bool(net.line.at[line_idx, "in_service"])
            loading = (
                float(net.res_line.at[line_idx, "loading_percent"])
                if in_service
                else 0.0
            )
            pl_mw = float(net.res_line.at[line_idx, "pl_mw"]) if in_service else 0.0
            p_from = float(net.res_line.at[line_idx, "p_from_mw"]) if in_service else 0.0
            p_to = float(net.res_line.at[line_idx, "p_to_mw"]) if in_service else 0.0
            is_viol = loading > self.LINE_LIMIT_PCT
            is_warn = not is_viol and loading >= self.LINE_WARN_PCT
            status = "violation" if is_viol else "warning" if is_warn else "healthy"
            lines.append(
                {
                    "line_id": int(line_idx),
                    "from_bus": int(net.line.at[line_idx, "from_bus"]),
                    "to_bus": int(net.line.at[line_idx, "to_bus"]),
                    "loading_percent": round(loading, 2),
                    "p_from_mw": round(p_from, 4),
                    "p_to_mw": round(p_to, 4),
                    "pl_mw": round(pl_mw, 5),
                    "in_service": in_service,
                    "status": status,
                }
            )
            if is_viol:
                thermal_violations.append(
                    {
                        "line_id": int(line_idx),
                        "loading_percent": round(loading, 2),
                        "limit_percent": self.LINE_LIMIT_PCT,
                    }
                )

        return GridPowerFlowResult(
            converged=True,
            provenance="calculated_power_flow_pandapower",
            ext_grid_import_mw=round(float(net.res_ext_grid["p_mw"].sum()), 4),
            total_load_mw=round(float(net.res_load["p_mw"].sum()), 4),
            total_gen_mw=round(float(net.res_sgen["p_mw"].sum()), 4),
            total_losses_mw=round(float(net.res_line["pl_mw"].sum()), 5),
            min_voltage_pu=round(float(net.res_bus["vm_pu"].min()), 4),
            max_voltage_pu=round(float(net.res_bus["vm_pu"].max()), 4),
            max_line_loading_pct=round(float(net.res_line["loading_percent"].max()), 2),
            voltage_violations=voltage_violations,
            thermal_violations=thermal_violations,
            buses=buses,
            lines=lines,
        )

    def run_power_flow(
        self,
        zone_demand_kw: dict[str, float],
        zone_der_kw: dict[str, float],
    ) -> GridPowerFlowResult:
        if self.use_pandapower and self.net is not None:
            res = self._run_pandapower(self.net, zone_demand_kw, zone_der_kw)
        else:
            res = self._solve_bfs(zone_demand_kw, zone_der_kw)
        self.latest_result = res
        return res

    def validate_schedule(
        self,
        zone_demand_kw: dict[str, float],
        zone_der_kw: dict[str, float],
    ) -> tuple[bool, list[str], GridPowerFlowResult]:
        if self.use_pandapower and self.net is not None:
            res = self._run_pandapower(
                copy.deepcopy(self.net), zone_demand_kw, zone_der_kw
            )
        else:
            res = self._solve_bfs(zone_demand_kw, zone_der_kw)

        reasons: list[str] = []
        if not res.converged:
            reasons.append("AC power flow failed to converge")
        if res.voltage_violations:
            reasons.append(
                f"{len(res.voltage_violations)} bus voltage violation(s) outside [{self.V_MIN_PU}, {self.V_MAX_PU}] p.u."
            )
        if res.thermal_violations:
            reasons.append(
                f"{len(res.thermal_violations)} line thermal violation(s) above {self.LINE_LIMIT_PCT}%"
            )
        return len(reasons) == 0, reasons, res

    def get_topology(self) -> dict[str, Any]:
        return {
            "benchmark": "IEEE 33-bus (case33bw)",
            "nominal_voltage_kv": VN_KV,
            "provenance": "benchmark_network",
            "solver_backend": "pandapower" if self.use_pandapower else "bfs_ac",
            "bus_count": 33,
            "line_count": len(IEEE33_LINES),
            "buses": [
                {
                    "bus_id": b,
                    "name": f"Bus {b}",
                    "vn_kv": VN_KV,
                    "zone_type": self._bus_zone_type(b),
                    "zone_id": self.zone_id_by_type.get(self._bus_zone_type(b)),
                }
                for b in range(33)
            ],
            "lines": [
                {
                    "line_id": lid,
                    "from_bus": fb,
                    "to_bus": tb,
                    "in_service": True,
                    "max_i_ka": max_i_ka,
                }
                for lid, fb, tb, _, _, max_i_ka in IEEE33_LINES
            ],
        }
