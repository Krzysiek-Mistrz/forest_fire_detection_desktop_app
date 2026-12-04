import math
import random

import server                       # stary server.py Mateusza: sprawdzamy, że liczymy to samo
from backend.hex_map import build_grid, in_grid, latlon_to_hex, summary

HOME = (50.0645, 19.9074)
AREA = 1_000_000
RADIUS = 6


def frontend_center(x, y):
    """Środek sześciokąta tak, jak liczy go src/hex-map.js (axialToMeters i metersToLatLng)."""
    side = math.sqrt(2 * AREA / (3 * math.sqrt(3)))
    east, north = math.sqrt(3) * side * (x + y / 2), 1.5 * side * y
    lat = HOME[0] + north / 111_320
    lon = HOME[1] + east / (111_320 * math.cos(math.radians(HOME[0])))
    return lat, lon, side


def random_point_in_hexagon(rng, side):
    """Losowy punkt (metry na wschód i na północ od środka) w całym sześciokącie, także przy rogach.

    Sześciokąt ma róg u góry, tak jak w hexCorners w src/hex-map.js.
    """
    apothem = side * math.sqrt(3) / 2           # odległość od środka do krawędzi
    while True:
        east, north = rng.uniform(-apothem, apothem), rng.uniform(-side, side)
        if abs(east / 2 + north * math.sqrt(3) / 2) <= apothem and abs(east / 2 - north * math.sqrt(3) / 2) <= apothem:
            return east, north


def test_points_land_in_the_hexagon_drawn_by_the_map():
    rng = random.Random(1)
    for x in range(-RADIUS, RADIUS + 1):
        for y in range(-RADIUS, RADIUS + 1):
            if not in_grid(x, y, RADIUS):
                continue
            lat, lon, side = frontend_center(x, y)
            for _ in range(50):
                east, north = random_point_in_hexagon(rng, side)
                dlat = north / 111_320
                dlon = east / (111_320 * math.cos(math.radians(HOME[0])))
                assert latlon_to_hex(lat + dlat, lon + dlon, *HOME, AREA) == (x, y)


def test_grid_has_127_cells():
    assert sum(1 for x in range(-RADIUS, RADIUS + 1) for y in range(-RADIUS, RADIUS + 1) if in_grid(x, y, RADIUS)) == 127


def test_same_grid_and_summary_as_old_server():
    zones = [{"id": "A", "x": 0, "y": 0, "z": 4}, {"id": "B", "x": 2, "y": -1, "z": 5}, {"id": "C", "x": -3, "y": 1, "z": 2}]
    assert build_grid(zones, RADIUS) == server.build_grid(zones)
    assert summary(zones, RADIUS, AREA) == server.calculate_summary(zones)
