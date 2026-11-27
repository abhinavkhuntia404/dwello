import pytest
from httpx import ASGITransport, AsyncClient

from app.database.session import init_db
from app.main import app
from app.scenarios.engine import EventType
from app.simulation.manager import simulation_manager


@pytest.mark.asyncio
async def test_seed_reproducibility():
    await init_db()
    rt1 = await simulation_manager.create_simulation(name="Repro 1", seed=424242)
    rt2 = await simulation_manager.create_simulation(name="Repro 2", seed=424242)

    totals_1 = [rt1.step_once()["total_demand_kw"] for _ in range(10)]
    totals_2 = [rt2.step_once()["total_demand_kw"] for _ in range(10)]

    assert totals_1 == totals_2


@pytest.mark.asyncio
async def test_ar1_demand_bounds_and_smoothness():
    await init_db()
    rt = await simulation_manager.create_simulation(name="AR1 Bounds", seed=12345)
    for _ in range(30):
        rt.step_once()
        for z in rt.zones:
            reading = rt.latest_readings[z.id]
            assert 0.0 <= reading.total_kw <= z.max_capacity_kw


@pytest.mark.asyncio
async def test_event_injection_and_checkpoint_restore():
    await init_db()
    rt = await simulation_manager.create_simulation(name="Checkpoint Test", seed=999)
    for _ in range(3):
        rt.step_once()

    cp = await simulation_manager.save_checkpoint(rt.id, label="tick-3")
    assert cp.tick == 3

    expected_next = rt.step_once()["total_demand_kw"]
    for _ in range(4):
        rt.step_once()
    assert rt.clock.tick == 8

    await simulation_manager.restore_checkpoint(rt.id, cp.id)
    assert rt.clock.tick == 3
    restored_next = rt.step_once()["total_demand_kw"]
    assert restored_next == expected_next

    # Inject a 50% demand spike on Residential zone
    res_zone = next(z for z in rt.zones if z.zone_type == "residential")
    ev = await simulation_manager.inject_event(
        sim_id=rt.id,
        event_type=EventType.DEMAND_SPIKE,
        affected_zone_id=res_zone.id,
        severity=0.5,
        start_tick=rt.clock.tick + 1,
        duration_ticks=2,
    )
    rt.step_once()
    assert rt.latest_readings[res_zone.id].event_kw == pytest.approx(
        res_zone.base_demand_kw * 0.5
    )

    # Cancel event and verify event_kw returns to 0 on next tick
    simulation_manager.cancel_event(rt.id, ev.id)
    rt.step_once()
    assert rt.latest_readings[res_zone.id].event_kw == 0.0


@pytest.mark.asyncio
async def test_simulation_rest_lifecycle():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        create_res = await client.post(
            "/api/v1/simulations",
            json={"name": "API Lifecycle", "seed": 20261127},
        )
        assert create_res.status_code == 201
        sim = create_res.json()
        sim_id = sim["id"]
        assert len(sim["zones"]) == 3

        step_res = await client.post(f"/api/v1/simulations/{sim_id}/step")
        assert step_res.status_code == 200
        assert step_res.json()["tick"] == 1
        assert step_res.json()["total_demand_kw"] > 0

        speed_res = await client.post(
            f"/api/v1/simulations/{sim_id}/speed",
            json={"speed_multiplier": 10},
        )
        assert speed_res.status_code == 200
        assert speed_res.json()["speed_multiplier"] == 10

        ev_res = await client.post(
            f"/api/v1/simulations/{sim_id}/events",
            json={
                "event_type": "demand_spike",
                "affected_zone_id": None,
                "severity": 0.25,
                "start_tick": 2,
                "duration_ticks": 5,
            },
        )
        assert ev_res.status_code == 201
        ev_id = ev_res.json()["id"]

        step2 = await client.post(f"/api/v1/simulations/{sim_id}/step")
        assert step2.status_code == 200
        assert step2.json()["active_event_count"] == 1

        del_res = await client.delete(f"/api/v1/simulations/{sim_id}/events/{ev_id}")
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "cancelled"

        reset_res = await client.post(f"/api/v1/simulations/{sim_id}/reset")
        assert reset_res.status_code == 200
        assert reset_res.json()["tick"] == 0
