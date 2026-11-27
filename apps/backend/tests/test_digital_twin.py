from datetime import datetime, timezone
import pytest
from httpx import ASGITransport, AsyncClient

from app.city.builder import build_default_city
from app.database.session import init_db
from app.digital_twin.engine import DigitalTwinEngine
from app.main import app


def test_digital_twin_drift_detection_calibration_and_rejection():
    zones, assets = build_default_city()
    twin = DigitalTwinEngine(zones, assets)
    initial_nodes = twin.physical_graph.number_of_nodes()
    initial_edges = twin.physical_graph.number_of_edges()

    # Too few observations -> candidate calibration must be rejected
    rejected_early = twin.calibrate()
    assert rejected_early.approved is False
    assert twin.active_version == 1

    # Feed 20 ticks of persistent +40% demand shift on Residential zone
    sim_time = datetime(2026, 11, 27, 8, 0, 0, tzinfo=timezone.utc)
    res_zone = next(z for z in zones if z.zone_type == "residential")
    preds = twin.predict_before_observe(sim_time, temperature_c=26.0, humidity_percent=60.0)
    assert preds[res_zone.id] > 0

    for t in range(1, 21):
        obs = {
            z.id: (preds[z.id] * 1.40 if z.id == res_zone.id else preds[z.id])
            for z in zones
        }
        twin.observe(
            tick=t,
            sim_time=sim_time,
            observed_zone_kw=obs,
            temperature_c=26.0,
            humidity_percent=60.0,
        )

    assert twin.drift_detected[res_zone.id] is True

    # Calibrate: should pass 30% holdout validation and promote to v3
    promoted = twin.calibrate()
    assert promoted.approved is True
    assert twin.active_version == promoted.version_number
    assert twin.zone_params[res_zone.id].scale_factor > 1.25

    # Physical graph must remain completely immutable
    assert twin.physical_graph.number_of_nodes() == initial_nodes
    assert twin.physical_graph.number_of_edges() == initial_edges

    # Rollback to v1
    rolled = twin.rollback(1)
    assert rolled.version_number == 1
    assert twin.active_version == 1
    assert twin.zone_params[res_zone.id].scale_factor == 1.0


@pytest.mark.asyncio
async def test_digital_twin_endpoints():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/simulations", json={"name": "Twin API Test", "seed": 555}
        )
        assert sim_res.status_code == 201
        sim_id = sim_res.json()["id"]

        for _ in range(3):
            await client.post(f"/api/v1/simulations/{sim_id}/step")

        twin_res = await client.get(f"/api/v1/simulations/{sim_id}/twin")
        assert twin_res.status_code == 200
        twin_data = twin_res.json()
        assert twin_data["physical_model"]["immutable_to_behavioural_calibration"] is True
        assert len(twin_data["zones"]) == 3
        assert len(twin_data["assets"]) == 12

        cal_res = await client.post(f"/api/v1/simulations/{sim_id}/twin/calibrate")
        assert cal_res.status_code == 200
        assert cal_res.json()["approved"] is False  # only 3 ticks < 12

        ver_res = await client.get(f"/api/v1/simulations/{sim_id}/twin/versions")
        assert ver_res.status_code == 200
        assert len(ver_res.json()) == 2
