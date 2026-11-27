import pytest
from httpx import ASGITransport, AsyncClient

from app.database.session import init_db
from app.grid.engine import GridEngine
from app.main import app


def test_ieee33_power_flow_and_balance():
    engine = GridEngine({"residential": "z1", "commercial": "z2", "industrial": "z3"})
    res = engine.run_power_flow(
        zone_demand_kw={"residential": 1000.0, "commercial": 1500.0, "industrial": 1200.0},
        zone_der_kw={"residential": 200.0, "commercial": 300.0, "industrial": 250.0},
    )
    assert res.converged is True
    assert len(res.buses) == 33
    assert len(res.lines) == 32
    # Power balance: ext_import + gen == load + losses
    lhs = res.ext_grid_import_mw + res.total_gen_mw
    rhs = res.total_load_mw + res.total_losses_mw
    assert lhs == pytest.approx(rhs, abs=1e-3)
    assert 0.85 <= res.min_voltage_pu <= 1.01


def test_validate_schedule_rejects_overloaded_network():
    engine = GridEngine({"residential": "z1", "commercial": "z2", "industrial": "z3"})
    feasible_ok, reasons_ok, _ = engine.validate_schedule(
        zone_demand_kw={"residential": 600.0, "commercial": 800.0, "industrial": 700.0},
        zone_der_kw={"residential": 300.0, "commercial": 400.0, "industrial": 400.0},
    )
    assert feasible_ok is True
    assert reasons_ok == []

    # Moderate overload (7.5 MW on 12.66 kV feeder) converges with voltage/thermal violations
    feasible_bad, reasons_bad, res_bad = engine.validate_schedule(
        zone_demand_kw={"residential": 2000.0, "commercial": 2500.0, "industrial": 3000.0},
        zone_der_kw={"residential": 0.0, "commercial": 0.0, "industrial": 0.0},
    )
    assert feasible_bad is False
    assert len(reasons_bad) > 0
    assert (len(res_bad.voltage_violations) + len(res_bad.thermal_violations)) > 0


@pytest.mark.asyncio
async def test_grid_endpoints():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/simulations", json={"name": "Grid API Test", "seed": 777}
        )
        assert sim_res.status_code == 201
        sim_id = sim_res.json()["id"]

        topo_res = await client.get(f"/api/v1/simulations/{sim_id}/grid/topology")
        assert topo_res.status_code == 200
        topo = topo_res.json()
        assert topo["bus_count"] == 33
        assert topo["line_count"] == 32

        step_res = await client.post(f"/api/v1/simulations/{sim_id}/step")
        assert step_res.status_code == 200

        state_res = await client.get(f"/api/v1/simulations/{sim_id}/grid/state")
        assert state_res.status_code == 200
        state = state_res.json()
        assert state["converged"] is True
        assert len(state["buses"]) == 33
        assert len(state["lines"]) == 32
