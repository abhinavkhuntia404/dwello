import pytest
from httpx import ASGITransport, AsyncClient

from app.database.session import init_db
from app.main import app


@pytest.mark.asyncio
async def test_research_comparison_and_exports():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/experiments/compare",
            json={
                "name": "Stress Test Benchmark",
                "seed": 20261127,
                "duration_ticks": 15,
                "scenario_name": "heatwave_solar_drop_ev_surge",
            },
        )
        assert res.status_code == 201
        exp = res.json()
        exp_id = exp["experiment_id"]
        assert set(exp["controllers"].keys()) == {"baseline", "centralized", "multi_agent"}
        for ctrl, m in exp["controllers"].items():
            assert m["peak_demand_kw"] > 0
            assert m["runtime_ms"] >= 0

        csv_res = await client.get(f"/api/v1/experiments/{exp_id}/export?format=csv")
        assert csv_res.status_code == 200
        assert "controller_type" in csv_res.text
        assert "multi_agent" in csv_res.text

        json_res = await client.get(f"/api/v1/experiments/{exp_id}/export?format=json")
        assert json_res.status_code == 200
        assert json_res.json()["experiment_id"] == exp_id


@pytest.mark.asyncio
async def test_end_to_end_pipeline_asset_health_and_time_travel():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/simulations",
            json={
                "name": "E2E System Test",
                "seed": 20261127,
                "operating_mode": "AUTONOMOUS",
            },
        )
        assert sim_res.status_code == 201
        sim_id = sim_res.json()["id"]

        # Step 5 ticks baseline
        for _ in range(5):
            await client.post(f"/api/v1/simulations/{sim_id}/step")

        # Inject cloud cover + EV surge
        await client.post(
            f"/api/v1/simulations/{sim_id}/events",
            json={
                "event_type": "cloud_cover",
                "affected_zone_id": None,
                "severity": 0.6,
                "start_tick": 6,
                "duration_ticks": 5,
            },
        )
        await client.post(
            f"/api/v1/simulations/{sim_id}/events",
            json={
                "event_type": "ev_surge",
                "affected_zone_id": None,
                "severity": 0.5,
                "start_tick": 6,
                "duration_ticks": 5,
            },
        )

        for _ in range(5):
            step_res = await client.post(f"/api/v1/simulations/{sim_id}/step")
            assert step_res.status_code == 200

        # Verify asset health
        health_res = await client.get(f"/api/v1/simulations/{sim_id}/asset-health")
        assert health_res.status_code == 200
        items = health_res.json()
        assert len(items) == 12
        assert all(i["provenance"] == "model_estimate" for i in items)
        assert all(5.0 <= i["health_score"] <= 100.0 for i in items)

        # Verify time-travel read-only tick inspection
        hist_res = await client.get(f"/api/v1/simulations/{sim_id}/history/3")
        assert hist_res.status_code == 200
        assert hist_res.json()["read_only"] is True
        assert hist_res.json()["tick"] == 3
