"""Wczytuje settings.yaml i sprawdza wartości."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from .rules import Thresholds


@dataclass(frozen=True)
class Settings:
    port: str
    baud_rate: int
    home_lat: float
    home_lon: float
    cell_area_m2: float
    grid_radius: int
    rules: Thresholds
    db_path: str
    server_host: str
    server_port: int
    frontend_dir: str


def load_settings(path: str) -> Settings:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    try:
        settings = Settings(
            port=str(raw["dongle"]["port"]),
            baud_rate=int(raw["dongle"]["baud_rate"]),
            home_lat=float(raw["map"]["home_lat"]),
            home_lon=float(raw["map"]["home_lon"]),
            cell_area_m2=float(raw["map"]["cell_area_m2"]),
            grid_radius=int(raw["map"]["grid_radius"]),
            rules=Thresholds(
                elevated_temp_c=float(raw["rules"]["elevated_temp_c"]),
                fire_temp_c=float(raw["rules"]["fire_temp_c"]),
                flame_confirm_s=float(raw["rules"]["flame_confirm_s"]),
                fire_hold_s=float(raw["rules"]["fire_hold_s"]),
                offline_after_s=float(raw["rules"]["offline_after_s"]),
            ),
            db_path=str(raw["database"]["path"]),
            server_host=str(raw["server"]["host"]),
            server_port=int(raw["server"]["port"]),
            frontend_dir=str(raw["server"]["frontend_dir"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: brakuje ustawienia albo ma złą wartość: {error}") from error

    if settings.rules.fire_temp_c <= settings.rules.elevated_temp_c:
        raise ValueError(f"{path}: fire_temp_c musi być większe niż elevated_temp_c")
    if settings.cell_area_m2 <= 0 or settings.grid_radius <= 0 or settings.rules.offline_after_s <= 0:
        raise ValueError(f"{path}: cell_area_m2, grid_radius i offline_after_s muszą być dodatnie")
    return settings
