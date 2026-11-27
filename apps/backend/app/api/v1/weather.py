from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel

from app.weather.engine import WeatherService

router = APIRouter(prefix="/weather", tags=["weather"])

_global_weather_service = WeatherService()


class WeatherPointOut(BaseModel):
    timestamp_utc: datetime
    temperature_c: float
    humidity_percent: float
    cloud_cover_percent: float
    precipitation_mm: float
    wind_speed_ms: float
    shortwave_radiation_wm2: float
    source: str
    provenance: str


class WeatherForecastOut(BaseModel):
    latitude: float
    longitude: float
    provider_name: str
    retrieved_at_utc: datetime
    attribution: str
    points: list[WeatherPointOut]


@router.get("/current", response_model=WeatherPointOut)
async def get_current_weather() -> WeatherPointOut:
    cache = await _global_weather_service.ensure_cached()
    pt = cache.points[0]
    return WeatherPointOut(**pt.__dict__)


@router.get("/forecast", response_model=WeatherForecastOut)
async def get_weather_forecast() -> WeatherForecastOut:
    cache = await _global_weather_service.ensure_cached()
    return WeatherForecastOut(
        latitude=cache.latitude,
        longitude=cache.longitude,
        provider_name=cache.provider_name,
        retrieved_at_utc=cache.retrieved_at_utc,
        attribution=cache.attribution,
        points=[WeatherPointOut(**p.__dict__) for p in cache.points[:24]],
    )


@router.post("/refresh", response_model=WeatherForecastOut)
async def refresh_weather() -> WeatherForecastOut:
    cache = await _global_weather_service.refresh()
    return WeatherForecastOut(
        latitude=cache.latitude,
        longitude=cache.longitude,
        provider_name=cache.provider_name,
        retrieved_at_utc=cache.retrieved_at_utc,
        attribution=cache.attribution,
        points=[WeatherPointOut(**p.__dict__) for p in cache.points[:24]],
    )
