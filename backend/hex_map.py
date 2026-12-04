"""Mapa z sześciokątów: GPS → (x, y), cała siatka i liczby do panelu.

Odpowiednik src/hex-map.js: te same wzory, tylko w drugą stronę. build_grid i summary
liczą te same pola, co server.py Mateusza.
"""

import math

from .rules import ELEVATED, FAILURE, FIRE, MODERATE, OK

SQRT3 = math.sqrt(3)
METERS_PER_DEGREE = 111_320     # tyle metrów ma jeden stopień szerokości geograficznej
NO_EQUIPMENT = 0                # biały sześciokąt: nie ma tam węzła

LEVEL_NAMES = {
    NO_EQUIPMENT: "No equipment installed",
    OK: "Sensor online — no fire risk detected",
    MODERATE: "Moderate fire risk",
    ELEVATED: "Elevated fire risk",
    FIRE: "Fire detected",
    FAILURE: "Sensor/device failure",
}


def hex_side(cell_area_m2: float) -> float:
    """Bok sześciokąta o danym polu (pole = 3√3/2 · bok²)."""
    return math.sqrt(2 * cell_area_m2 / (3 * SQRT3))


def latlon_to_hex(lat: float, lon: float, home_lat: float, home_lon: float, cell_area_m2: float) -> tuple[int, int]:
    """GPS → numer sześciokąta (x, y). Zaokrąglanie: redblobgames.com/grids/hexagons/#rounding"""
    side = hex_side(cell_area_m2)
    north = (lat - home_lat) * METERS_PER_DEGREE                                    # metry na północ od HOME
    east = (lon - home_lon) * METERS_PER_DEGREE * math.cos(math.radians(home_lat))  # metry na wschód

    fy = north / (1.5 * side)               # współrzędne z ułamkiem, np. 2.4
    fx = east / (SQRT3 * side) - fy / 2
    fz = -fx - fy
    x, y, z = round(fx), round(fy), round(fz)
    dx, dy, dz = abs(x - fx), abs(y - fy), abs(z - fz)
    if dx > dy and dx > dz:                 # zaokrąglenie musi spełniać x + y + z = 0
        x = -y - z
    elif dy > dz:
        y = -x - z
    return x, y


def in_grid(x: int, y: int, radius: int) -> bool:
    """Czy sześciokąt jest najwyżej `radius` kroków od środka mapy."""
    return max(abs(x), abs(y), abs(x + y)) <= radius


def build_grid(zones: list[dict], radius: int) -> list[dict]:
    """Wszystkie sześciokąty, wiersz po wierszu; te bez węzła mają poziom 0 (biały)."""
    by_position = {(zone["x"], zone["y"]): zone for zone in zones}
    cells = []
    for y in range(-radius, radius + 1):
        for x in range(-radius, radius + 1):
            if not in_grid(x, y, radius):
                continue
            zone = by_position.get((x, y))
            level = zone["z"] if zone else NO_EQUIPMENT
            cells.append({"id": zone["id"] if zone else None, "x": x, "y": y, "z": level,
                          "configured": zone is not None, "has_sensor": level != NO_EQUIPMENT})
    return cells


def summary(zones: list[dict], radius: int, cell_area_m2: float) -> dict:
    """Liczby do panelu nad mapą."""

    def count(*levels):
        return sum(1 for zone in zones if zone["z"] in levels)

    grid_cells = 1 + 3 * radius * (radius + 1)                  # tyle sześciokątów mieści się w promieniu
    sensors = count(OK, MODERATE, ELEVATED, FIRE, FAILURE)      # strefy z węzłem
    monitored = count(OK, MODERATE, ELEVATED, FIRE)             # strefy z działającym węzłem
    return {
        "grid_cells": grid_cells,
        "configured_zones": len(zones),
        "sensor_zones": sensors,
        "monitored_zones": monitored,
        "unmonitored_zones": grid_cells - monitored,
        "no_equipment_zones": grid_cells - sensors,
        "monitored_area_m2": monitored * cell_area_m2,
        "fire_zones": count(FIRE),
        "risk_zones": count(MODERATE, ELEVATED),
        "sensor_failure_zones": count(FAILURE),
        "cell_area_m2": cell_area_m2,
        "grid_radius": radius,
    }
