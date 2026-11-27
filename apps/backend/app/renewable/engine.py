from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SolarAssetState:
    asset_id: str
    zone_id: str
    rated_kw: float
    inverter_efficiency: float = 0.96
    temp_coeff_per_c: float = -0.004  # -0.4% per degree above 25C
    available_kw: float = 0.0
    actual_kw: float = 0.0
    curtailed_kw: float = 0.0


class SolarEngine:
    """
    Rooftop and distributed solar PV generation model:
        P_solar(t) = P_rated * (G(t) / G_STC) * eta(t)
    Strictly bounded to [0, P_rated].
    """

    G_STC = 1000.0  # W/m^2 standard test condition

    def __init__(self, assets: list[SolarAssetState]) -> None:
        self.assets: dict[str, SolarAssetState] = {a.asset_id: a for a in assets}

    def step_asset(
        self,
        asset_id: str,
        irradiance_wm2: float,
        ambient_temp_c: float,
        cloud_cover_percent: float,
        solar_drop_factor: float = 0.0,
        curtailment_ratio: float = 0.0,
    ) -> SolarAssetState:
        asset = self.assets[asset_id]
        # Panel cell temperature approximation (NOCT-style offset)
        cell_temp_c = ambient_temp_c + (irradiance_wm2 / 800.0) * 20.0
        temp_factor = max(
            0.70, 1.0 + asset.temp_coeff_per_c * max(0.0, cell_temp_c - 25.0)
        )
        # Additional cloud attenuation if synthetic cloud cover exceeds baseline
        cloud_factor = max(0.05, 1.0 - 0.55 * (cloud_cover_percent / 100.0))
        event_factor = max(0.0, 1.0 - solar_drop_factor)

        raw_kw = (
            asset.rated_kw
            * (max(0.0, irradiance_wm2) / self.G_STC)
            * asset.inverter_efficiency
            * temp_factor
            * cloud_factor
            * event_factor
        )
        available_kw = round(max(0.0, min(asset.rated_kw, raw_kw)), 3)
        curtail = max(0.0, min(1.0, curtailment_ratio))
        actual_kw = round(available_kw * (1.0 - curtail), 3)
        curtailed_kw = round(available_kw - actual_kw, 3)

        asset.available_kw = available_kw
        asset.actual_kw = actual_kw
        asset.curtailed_kw = curtailed_kw
        return asset
