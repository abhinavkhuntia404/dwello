from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass
class ZoneSpec:
    id: str
    name: str
    zone_type: str
    latitude: float
    longitude: float
    base_demand_kw: float
    max_capacity_kw: float
    population_or_occupancy: int
    provenance: str = "synthetic"


@dataclass
class AssetSpec:
    id: str
    zone_id: str
    name: str
    asset_type: str  # load | solar | battery | ev_charger
    capacity_kw: float
    capacity_kwh: float | None = None
    parameters: dict = field(default_factory=dict)
    status: str = "available"
    provenance: str = "synthetic"


DEFAULT_ZONE_TEMPLATES = [
    {
        "name": "Residential",
        "zone_type": "residential",
        "lat_offset": 0.012,
        "lon_offset": -0.010,
        "base_demand_kw": 1200.0,
        "max_capacity_kw": 2600.0,
        "occupancy": 18500,
        "solar_kw": 450.0,
        "battery_kw": 250.0,
        "battery_kwh": 600.0,
        "ev_kw": 300.0,
    },
    {
        "name": "Commercial",
        "zone_type": "commercial",
        "lat_offset": 0.0,
        "lon_offset": 0.0,
        "base_demand_kw": 1800.0,
        "max_capacity_kw": 3600.0,
        "occupancy": 9200,
        "solar_kw": 650.0,
        "battery_kw": 400.0,
        "battery_kwh": 1000.0,
        "ev_kw": 500.0,
    },
    {
        "name": "Industrial",
        "zone_type": "industrial",
        "lat_offset": -0.014,
        "lon_offset": 0.015,
        "base_demand_kw": 2400.0,
        "max_capacity_kw": 4800.0,
        "occupancy": 3100,
        "solar_kw": 800.0,
        "battery_kw": 500.0,
        "battery_kwh": 1400.0,
        "ev_kw": 200.0,
    },
]


def build_default_city(
    center_lat: float = 12.9716,
    center_lon: float = 77.5946,
    enable_solar: bool = True,
    enable_batteries: bool = True,
    enable_ev: bool = True,
) -> tuple[list[ZoneSpec], list[AssetSpec]]:
    """Build the 3-zone synthetic Bengaluru reference city and its DER assets."""
    zones: list[ZoneSpec] = []
    assets: list[AssetSpec] = []

    for tpl in DEFAULT_ZONE_TEMPLATES:
        zone_id = str(uuid.uuid4())
        zones.append(
            ZoneSpec(
                id=zone_id,
                name=tpl["name"],
                zone_type=tpl["zone_type"],
                latitude=round(center_lat + tpl["lat_offset"], 6),
                longitude=round(center_lon + tpl["lon_offset"], 6),
                base_demand_kw=tpl["base_demand_kw"],
                max_capacity_kw=tpl["max_capacity_kw"],
                population_or_occupancy=tpl["occupancy"],
            )
        )

        # Primary aggregated load asset
        assets.append(
            AssetSpec(
                id=str(uuid.uuid4()),
                zone_id=zone_id,
                name=f"{tpl['name']} Feeder Load",
                asset_type="load",
                capacity_kw=tpl["max_capacity_kw"],
                parameters={"base_demand_kw": tpl["base_demand_kw"]},
            )
        )

        if enable_solar:
            assets.append(
                AssetSpec(
                    id=str(uuid.uuid4()),
                    zone_id=zone_id,
                    name=f"{tpl['name']} Rooftop Solar",
                    asset_type="solar",
                    capacity_kw=tpl["solar_kw"],
                    parameters={"efficiency": 0.19, "tilt_deg": 13.0},
                )
            )

        if enable_batteries:
            assets.append(
                AssetSpec(
                    id=str(uuid.uuid4()),
                    zone_id=zone_id,
                    name=f"{tpl['name']} BESS",
                    asset_type="battery",
                    capacity_kw=tpl["battery_kw"],
                    capacity_kwh=tpl["battery_kwh"],
                    parameters={
                        "initial_soc": 0.55,
                        "min_soc": 0.10,
                        "max_soc": 0.95,
                        "charge_efficiency": 0.94,
                        "discharge_efficiency": 0.94,
                    },
                )
            )

        if enable_ev:
            assets.append(
                AssetSpec(
                    id=str(uuid.uuid4()),
                    zone_id=zone_id,
                    name=f"{tpl['name']} EV Hub",
                    asset_type="ev_charger",
                    capacity_kw=tpl["ev_kw"],
                    parameters={"ports": 20, "flexible": True},
                )
            )

    return zones, assets
