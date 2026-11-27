import random
from datetime import datetime, timezone
import pytest
from httpx import ASGITransport, AsyncClient

from app.database.session import init_db
from app.ev.engine import EVEngine, EVHubState, EVSession
from app.main import app
from app.renewable.engine import SolarAssetState, SolarEngine
from app.storage.engine import BatteryEngine, BatteryState
from app.weather.engine import DeterministicFallbackWeatherProvider, WeatherService


@pytest.mark.asyncio
async def test_weather_fallback_and_interpolation():
    class FailingProvider:
        async def fetch_hourly(self, latitude: float, longitude: float):
            raise RuntimeError("offline")

    svc = WeatherService(provider=DeterministicFallbackWeatherProvider())
    origin = datetime(2026, 11, 27, 6, 0, 0, tzinfo=timezone.utc)
    await svc.ensure_cached(origin_utc=origin)
    pt = svc.interpolate_at(datetime(2026, 11, 27, 6, 30, 0, tzinfo=timezone.utc))
    assert pt.source == "fallback_synthetic"
    assert pt.shortwave_radiation_wm2 >= 0.0


def test_solar_never_exceeds_rated_capacity():
    asset = SolarAssetState(asset_id="s1", zone_id="z1", rated_kw=500.0)
    engine = SolarEngine([asset])
    res = engine.step_asset(
        "s1", irradiance_wm2=1500.0, ambient_temp_c=20.0, cloud_cover_percent=0.0
    )
    initial_kw = res.actual_kw
    assert 0.0 <= initial_kw <= 500.0

    dropped = engine.step_asset(
        "s1",
        irradiance_wm2=800.0,
        ambient_temp_c=25.0,
        cloud_cover_percent=10.0,
        solar_drop_factor=0.5,
    )
    assert dropped.actual_kw < initial_kw


def test_battery_energy_conservation_and_soc_limits():
    bat = BatteryState(
        asset_id="b1",
        zone_id="z1",
        capacity_kwh=100.0,
        max_charge_kw=50.0,
        max_discharge_kw=50.0,
        soc=0.94,
        soc_min=0.10,
        soc_max=0.95,
    )
    engine = BatteryEngine([bat])
    for _ in range(100):
        engine.step_battery("b1", requested_power_kw=50.0, dt_seconds=60.0)
    assert bat.soc <= 0.95

    for _ in range(300):
        engine.step_battery("b1", requested_power_kw=-50.0, dt_seconds=60.0)
    assert bat.soc >= 0.10

    unavail = engine.step_battery(
        "b1", requested_power_kw=25.0, dt_seconds=60.0, available=False
    )
    assert unavail.power_kw == 0.0


def test_ev_stops_at_departure_and_energy_requirement():
    hub = EVHubState(
        asset_id="ev1",
        zone_id="z1",
        max_hub_kw=100.0,
        sessions=[
            EVSession(
                session_id="sess-1",
                zone_id="z1",
                arrival_tick=5,
                departure_tick=10,
                energy_required_kwh=1.0,
                charger_rating_kw=22.0,
            )
        ],
    )
    engine = EVEngine([hub])
    rng = random.Random(1)

    # Before arrival
    engine.step_hub("ev1", tick=4, dt_seconds=1.0, rng=rng)
    assert hub.total_power_kw == 0.0

    # During window
    engine.step_hub("ev1", tick=6, dt_seconds=1.0, rng=rng)
    assert hub.total_power_kw > 0.0

    # After departure
    engine.step_hub("ev1", tick=10, dt_seconds=1.0, rng=rng)
    assert hub.sessions[0].current_power_kw == 0.0


@pytest.mark.asyncio
async def test_weather_endpoint():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/weather/forecast")
        assert res.status_code == 200
        data = res.json()
        assert len(data["points"]) > 0
        assert data["provider_name"] in ("open_meteo", "fallback_synthetic")
