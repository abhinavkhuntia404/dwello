from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol

import httpx

logger = logging.getLogger("dwello.weather")


@dataclass
class WeatherPoint:
    """Single timestamped meteorological observation or forecast point."""

    timestamp_utc: datetime
    temperature_c: float
    humidity_percent: float
    cloud_cover_percent: float
    precipitation_mm: float
    wind_speed_ms: float
    shortwave_radiation_wm2: float
    source: str  # open_meteo | fallback_synthetic
    provenance: str  # forecast | observation | synthetic


@dataclass
class WeatherCache:
    """Cached weather series with explicit retrieval metadata and attribution."""

    latitude: float
    longitude: float
    provider_name: str
    retrieved_at_utc: datetime
    timezone_name: str = "UTC"
    attribution: str = "Open-Meteo.com (CC BY 4.0) / DWELLO Deterministic Fallback"
    points: list[WeatherPoint] = field(default_factory=list)


class WeatherProvider(Protocol):
    async def fetch_hourly(
        self, latitude: float, longitude: float
    ) -> WeatherCache: ...


class DeterministicFallbackWeatherProvider:
    """
    Deterministic Bengaluru-reference meteorological fallback when external
    weather APIs are unavailable or offline. Clearly labelled fallback_synthetic.
    """

    async def fetch_hourly(
        self,
        latitude: float,
        longitude: float,
        origin_utc: datetime | None = None,
        hours: int = 48,
    ) -> WeatherCache:
        base = origin_utc or datetime(2026, 11, 27, 0, 0, 0, tzinfo=timezone.utc)
        base = base.replace(minute=0, second=0, microsecond=0)
        points: list[WeatherPoint] = []

        for h in range(hours):
            ts = base + timedelta(hours=h)
            # Bengaluru local solar time (~UTC+5.5)
            local_hour = (ts.hour + 5.5) % 24.0
            # Diurnal temperature: min ~20.5C at 05:30, max ~29.5C at 14:30
            temp_c = 25.0 + 4.5 * math.sin((local_hour - 8.5) * math.pi / 12.0)
            humidity = max(35.0, min(92.0, 68.0 - 20.0 * math.sin((local_hour - 8.5) * math.pi / 12.0)))
            cloud_cover = 22.0 + 12.0 * math.sin(h * 0.35)
            wind_speed = 3.2 + 1.1 * math.cos(h * 0.25)

            # Clear-sky irradiance approximation (06:00 to 18:00 local)
            if 6.0 <= local_hour <= 18.0:
                solar_elev = math.sin((local_hour - 6.0) * math.pi / 12.0)
                clear_sky = 920.0 * (solar_elev ** 1.15)
                radiation = clear_sky * (1.0 - 0.65 * (cloud_cover / 100.0))
            else:
                radiation = 0.0

            points.append(
                WeatherPoint(
                    timestamp_utc=ts,
                    temperature_c=round(temp_c, 2),
                    humidity_percent=round(humidity, 1),
                    cloud_cover_percent=round(cloud_cover, 1),
                    precipitation_mm=0.0,
                    wind_speed_ms=round(wind_speed, 2),
                    shortwave_radiation_wm2=round(max(0.0, radiation), 2),
                    source="fallback_synthetic",
                    provenance="synthetic",
                )
            )

        return WeatherCache(
            latitude=latitude,
            longitude=longitude,
            provider_name="fallback_synthetic",
            retrieved_at_utc=datetime.now(timezone.utc),
            points=points,
        )


class OpenMeteoProvider:
    """Open-Meteo REST provider with strict validation and fallback delegation."""

    BASE_URL = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, timeout_seconds: float = 5.0) -> None:
        self.timeout_seconds = timeout_seconds
        self.fallback = DeterministicFallbackWeatherProvider()

    async def fetch_hourly(
        self, latitude: float, longitude: float
    ) -> WeatherCache:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "cloud_cover",
                    "precipitation",
                    "wind_speed_10m",
                    "shortwave_radiation",
                ]
            ),
            "timezone": "UTC",
            "forecast_days": 2,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(self.BASE_URL, params=params)
                resp.raise_for_status()
                data = resp.json()

            hourly = data["hourly"]
            times = hourly["time"]
            points: list[WeatherPoint] = []
            for idx, iso_str in enumerate(times):
                ts = datetime.fromisoformat(iso_str).replace(tzinfo=timezone.utc)
                points.append(
                    WeatherPoint(
                        timestamp_utc=ts,
                        temperature_c=float(hourly["temperature_2m"][idx]),
                        humidity_percent=float(hourly["relative_humidity_2m"][idx]),
                        cloud_cover_percent=float(hourly["cloud_cover"][idx]),
                        precipitation_mm=float(hourly["precipitation"][idx]),
                        wind_speed_ms=float(hourly["wind_speed_10m"][idx]),
                        shortwave_radiation_wm2=max(
                            0.0, float(hourly["shortwave_radiation"][idx])
                        ),
                        source="open_meteo",
                        provenance="forecast",
                    )
                )
            if not points:
                raise ValueError("Empty Open-Meteo hourly payload")

            return WeatherCache(
                latitude=latitude,
                longitude=longitude,
                provider_name="open_meteo",
                retrieved_at_utc=datetime.now(timezone.utc),
                points=points,
            )
        except Exception as exc:
            logger.warning(
                "Open-Meteo unavailable (%s); using deterministic fallback weather.",
                exc,
            )
            return await self.fallback.fetch_hourly(latitude, longitude)


class WeatherService:
    """
    Caches weather observations/forecasts and interpolates them into simulation time.
    Applies synthetic weather disturbances separately without mutating cached data.
    """

    def __init__(
        self,
        latitude: float = 12.9716,
        longitude: float = 77.5946,
        provider: WeatherProvider | None = None,
    ) -> None:
        self.latitude = latitude
        self.longitude = longitude
        self.provider: WeatherProvider = provider or OpenMeteoProvider()
        self.fallback = DeterministicFallbackWeatherProvider()
        self.cache: WeatherCache | None = None

    async def ensure_cached(self, origin_utc: datetime | None = None) -> WeatherCache:
        if self.cache is None:
            self.cache = await self.provider.fetch_hourly(
                self.latitude, self.longitude
            )
            # If simulation origin is outside the live Open-Meteo window (e.g. fixed test date),
            # fall back to deterministic series aligned with origin_utc so interpolation is realistic.
            if origin_utc is not None and self.cache.points:
                first_ts = self.cache.points[0].timestamp_utc
                last_ts = self.cache.points[-1].timestamp_utc
                if origin_utc < first_ts or origin_utc > last_ts:
                    self.cache = await self.fallback.fetch_hourly(
                        self.latitude, self.longitude, origin_utc=origin_utc
                    )
        return self.cache

    async def refresh(self) -> WeatherCache:
        self.cache = await self.provider.fetch_hourly(self.latitude, self.longitude)
        return self.cache

    def interpolate_at(self, sim_time: datetime) -> WeatherPoint:
        """Linearly interpolate cached hourly weather to simulation timestamp."""
        if self.cache is None or not self.cache.points:
            raise RuntimeError("Weather cache not initialized")

        pts = self.cache.points
        if sim_time <= pts[0].timestamp_utc:
            return pts[0]
        if sim_time >= pts[-1].timestamp_utc:
            return pts[-1]

        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            if p0.timestamp_utc <= sim_time <= p1.timestamp_utc:
                span = (p1.timestamp_utc - p0.timestamp_utc).total_seconds()
                alpha = (
                    (sim_time - p0.timestamp_utc).total_seconds() / span
                    if span > 0
                    else 0.0
                )
                return WeatherPoint(
                    timestamp_utc=sim_time,
                    temperature_c=round(
                        p0.temperature_c + alpha * (p1.temperature_c - p0.temperature_c),
                        2,
                    ),
                    humidity_percent=round(
                        p0.humidity_percent
                        + alpha * (p1.humidity_percent - p0.humidity_percent),
                        1,
                    ),
                    cloud_cover_percent=round(
                        p0.cloud_cover_percent
                        + alpha * (p1.cloud_cover_percent - p0.cloud_cover_percent),
                        1,
                    ),
                    precipitation_mm=round(
                        p0.precipitation_mm
                        + alpha * (p1.precipitation_mm - p0.precipitation_mm),
                        2,
                    ),
                    wind_speed_ms=round(
                        p0.wind_speed_ms + alpha * (p1.wind_speed_ms - p0.wind_speed_ms),
                        2,
                    ),
                    shortwave_radiation_wm2=round(
                        max(
                            0.0,
                            p0.shortwave_radiation_wm2
                            + alpha
                            * (p1.shortwave_radiation_wm2 - p0.shortwave_radiation_wm2),
                        ),
                        2,
                    ),
                    source=p0.source,
                    provenance=p0.provenance,
                )

        return pts[-1]
