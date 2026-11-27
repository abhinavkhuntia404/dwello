import pytest
from httpx import ASGITransport, AsyncClient

from app.automation.controller import AutomationController
from app.city.builder import build_default_city
from app.database.session import init_db
from app.grid.engine import GridEngine
from app.main import app
from app.storage.engine import BatteryState


def test_automation_modes_and_infeasible_rejection():
    zones, assets = build_default_city()
    grid = GridEngine({z.zone_type: z.id for z in zones})
    bats = [
        BatteryState(
            asset_id=a.id,
            zone_id=a.zone_id,
            capacity_kwh=a.capacity_kwh or 600.0,
            max_charge_kw=a.capacity_kw,
            max_discharge_kw=a.capacity_kw,
        )
        for a in assets
        if a.asset_type == "battery"
    ]
    ctrl = AutomationController(controller_type="multi_agent")

    normal_dem = {z.id: z.base_demand_kw * 0.45 for z in zones}
    normal_sol = {z.id: 300.0 for z in zones}
    before_grid = grid.run_power_flow(
        {z.zone_type: normal_dem[z.id] for z in zones},
        {z.zone_type: 300.0 for z in zones},
    )

    # OBSERVE_ONLY executes nothing
    prop_obs, rec_obs = ctrl.evaluate_tick(
        tick=1,
        operating_mode="OBSERVE_ONLY",
        zones=zones,
        zone_demand_kw=normal_dem,
        zone_solar_kw=normal_sol,
        batteries=bats,
        zone_flex_ev_kw={z.id: 50.0 for z in zones},
        grid_engine=grid,
        before_grid=before_grid,
        dt_seconds=1.0,
    )
    assert prop_obs is None
    assert rec_obs.validation_status == "observe_only"

    # MANUAL queues pending_approval and requires explicit approval
    prop_man, rec_man = ctrl.evaluate_tick(
        tick=2,
        operating_mode="MANUAL",
        zones=zones,
        zone_demand_kw=normal_dem,
        zone_solar_kw=normal_sol,
        batteries=bats,
        zone_flex_ev_kw={z.id: 50.0 for z in zones},
        grid_engine=grid,
        before_grid=before_grid,
        dt_seconds=1.0,
    )
    assert prop_man is None
    assert rec_man.validation_status == "pending_approval"
    approved_prop = ctrl.approve_decision(rec_man.decision_id)
    assert approved_prop is not None

    # AUTONOMOUS rejects infeasible extreme overload and activates fallback
    extreme_dem = {z.id: 4000.0 for z in zones}
    _, rec_bad = ctrl.evaluate_tick(
        tick=3,
        operating_mode="AUTONOMOUS",
        zones=zones,
        zone_demand_kw=extreme_dem,
        zone_solar_kw={z.id: 0.0 for z in zones},
        batteries=bats,
        zone_flex_ev_kw={z.id: 100.0 for z in zones},
        grid_engine=grid,
        before_grid=before_grid,
        dt_seconds=1.0,
    )
    assert rec_bad.rejection_reason is not None
    assert ctrl.rejected_count >= 1


@pytest.mark.asyncio
async def test_automation_endpoints():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/simulations",
            json={
                "name": "Automation API Test",
                "seed": 321,
                "operating_mode": "AUTONOMOUS",
            },
        )
        assert sim_res.status_code == 201
        sim_id = sim_res.json()["id"]

        await client.post(f"/api/v1/simulations/{sim_id}/step")

        status_res = await client.get(f"/api/v1/simulations/{sim_id}/automation")
        assert status_res.status_code == 200
        assert status_res.json()["operating_mode"] == "AUTONOMOUS"
        assert status_res.json()["total_decisions"] >= 1

        dec_res = await client.get(
            f"/api/v1/simulations/{sim_id}/automation/decisions"
        )
        assert dec_res.status_code == 200
        assert len(dec_res.json()) >= 1
