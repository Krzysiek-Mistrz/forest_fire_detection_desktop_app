"""Forest Watch web server and REST API (Python standard library only)."""

from __future__ import annotations

import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


# =============================================================================
# CONFIGURATION — edit HOME, CELL_AREA_M2, GRID_RADIUS, and INITIAL_ZONES here.
# =============================================================================

HOST = "127.0.0.1"
PORT = 8000

HOME = {
    "lat": 50.0645,
    "lon": 19.9074,
}

# Physical area represented by one hexagon. This is the only cell-size setting.
CELL_AREA_M2 = 1_000_000  # 1 km²

# A radius of 6 creates 127 hexagons: 1 + 3 * r * (r + 1).
# Every grid cell defaults to level 0 (white: no equipment installed).
GRID_RADIUS = 6

# DEMO ZONES — 35 example entries. Each entry describes one configured location.
# z=0: no equipment installed (white)
# z=1: sensor online, no fire risk detected (green)
# z=2: moderate fire risk (yellow)
# z=3: elevated fire risk (orange)
# z=4: fire detected (red)
# z=5: sensor/device failure (blue; excluded from monitored area)
INITIAL_ZONES = [
    {"id": "S01", "x":  0, "y":  0, "z": 1},  # Online, no fire risk
    {"id": "S02", "x":  1, "y":  0, "z": 2},  # Moderate risk
    {"id": "S03", "x":  0, "y":  1, "z": 3},  # Elevated risk
    {"id": "S04", "x": -1, "y":  1, "z": 4},  # Fire detected
    {"id": "S05", "x": -1, "y":  0, "z": 1},  # Online, no fire risk
    {"id": "S06", "x":  1, "y": -1, "z": 2},  # Moderate risk
    {"id": "S07", "x":  2, "y": -1, "z": 5},  # Device failure
    {"id": "S08", "x":  2, "y":  0, "z": 0},  # No equipment installed
    {"id": "S09", "x":  0, "y": -1, "z": 3},  # Elevated risk
    {"id": "S10", "x": -2, "y":  1, "z": 4},  # Fire detected
    {"id": "S11", "x":  2, "y": -2, "z": 1},
    {"id": "S12", "x":  3, "y": -2, "z": 2},
    {"id": "S13", "x":  3, "y": -1, "z": 3},
    {"id": "S14", "x":  3, "y":  0, "z": 1},
    {"id": "S15", "x":  2, "y":  1, "z": 2},
    {"id": "S16", "x":  1, "y":  2, "z": 1},
    {"id": "S17", "x":  0, "y":  2, "z": 3},
    {"id": "S18", "x": -1, "y":  2, "z": 2},
    {"id": "S19", "x": -2, "y":  2, "z": 1},
    {"id": "S20", "x": -3, "y":  2, "z": 4},  # Fire detected
    {"id": "S21", "x": -3, "y":  1, "z": 1},
    {"id": "S22", "x": -2, "y":  0, "z": 2},
    {"id": "S23", "x": -2, "y": -1, "z": 3},
    {"id": "S24", "x": -2, "y": -2, "z": 1},
    {"id": "S25", "x": -1, "y": -2, "z": 4},  # Fire detected
    {"id": "S26", "x":  0, "y": -2, "z": 2},
    {"id": "S27", "x":  1, "y": -2, "z": 5},  # Device failure
    {"id": "S28", "x":  3, "y": -3, "z": 1},
    {"id": "S29", "x":  4, "y": -2, "z": 3},
    {"id": "S30", "x":  4, "y": -1, "z": 2},
    {"id": "S31", "x":  4, "y":  0, "z": 1},
    {"id": "S32", "x":  3, "y":  1, "z": 4},  # Fire detected
    {"id": "S33", "x": -4, "y":  2, "z": 1},
    {"id": "S34", "x": -4, "y":  1, "z": 5},  # Device failure
    {"id": "S35", "x":  1, "y":  3, "z": 2},
]

# =============================================================================
# END OF CONFIGURATION
# =============================================================================

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
ZONES_FILE = DATA_DIR / "zones.json"
STATE_FILE = DATA_DIR / "app_state.json"
LOCK = threading.RLock()

LEVEL_NAMES = {
    0: "No equipment installed",
    1: "Sensor online — no fire risk detected",
    2: "Moderate fire risk",
    3: "Elevated fire risk",
    4: "Fire detected",
    5: "Sensor/device failure",
}


def normalize_zone(raw: dict) -> dict:
    """Validate and normalize a single configured zone."""
    if not isinstance(raw, dict):
        raise ValueError("Each zone must be an object with id, x, y, and z fields.")

    try:
        x = int(raw["x"])
        y = int(raw["y"])
        z = int(raw["z"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Each zone must contain numeric x, y, and z fields.")

    if not -GRID_RADIUS <= x <= GRID_RADIUS or not -GRID_RADIUS <= y <= GRID_RADIUS:
        raise ValueError(f"Coordinates x/y must fit within a grid radius of {GRID_RADIUS}.")
    if max(abs(x), abs(y), abs(x + y)) > GRID_RADIUS:
        raise ValueError(f"Position ({x}, {y}) is outside the grid.")
    if z not in range(6):
        raise ValueError("The z level must be an integer from 0 to 5.")

    zone_id = str(raw.get("id") or f"X{x}_Y{y}").strip()
    if not zone_id or len(zone_id) > 40:
        raise ValueError("The zone ID must contain between 1 and 40 characters.")

    return {"id": zone_id, "x": x, "y": y, "z": z}


def write_zones(zones: list[dict]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    temporary = ZONES_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(zones, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(ZONES_FILE)


def unique_zones(zones: list[dict]) -> list[dict]:
    """Keep one zone per x/y position; the last entry takes precedence."""
    by_position = {}
    for zone in zones:
        by_position[(zone["x"], zone["y"])] = zone
    return sorted(by_position.values(), key=lambda item: (item["y"], item["x"]))


def save_data_version() -> None:
    STATE_FILE.write_text(
        json.dumps({"schema_version": 3}, indent=2),
        encoding="utf-8",
    )


def load_zones() -> list[dict]:
    """Load persisted zones and seed/migrate demo entries when needed."""
    DATA_DIR.mkdir(exist_ok=True)
    initial = unique_zones([normalize_zone(zone) for zone in INITIAL_ZONES])

    if not ZONES_FILE.exists():
        write_zones(initial)
        save_data_version()
        return initial

    try:
        raw_zones = json.loads(ZONES_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw_zones, list):
            raise ValueError("zones.json must contain a JSON array.")
        saved = unique_zones([normalize_zone(zone) for zone in raw_zones])

        # Migrate older installations once: add current demo entries while
        # preserving saved values for positions already present in the data file.
        state_version = 0
        if STATE_FILE.exists():
            try:
                state_data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                state_version = int(state_data.get("schema_version", 0))
            except (json.JSONDecodeError, AttributeError, TypeError, ValueError):
                state_version = 0

        if state_version < 3:
            by_position = {(zone["x"], zone["y"]): zone for zone in initial}
            for zone in saved:
                by_position[(zone["x"], zone["y"])] = zone
            saved = unique_zones(list(by_position.values()))
            write_zones(saved)
            save_data_version()

        return saved
    except (json.JSONDecodeError, ValueError) as error:
        raise RuntimeError(f"Could not read {ZONES_FILE}: {error}") from error


def get_zones() -> list[dict]:
    with LOCK:
        return load_zones()


def build_grid(zones: list[dict]) -> list[dict]:
    """Build the complete grid; unconfigured cells default to white level 0."""
    zones_by_position = {(zone["x"], zone["y"]): zone for zone in zones}
    grid = []

    for x in range(-GRID_RADIUS, GRID_RADIUS + 1):
        for y in range(-GRID_RADIUS, GRID_RADIUS + 1):
            if max(abs(x), abs(y), abs(x + y)) > GRID_RADIUS:
                continue

            zone = zones_by_position.get((x, y))
            level = zone["z"] if zone else 0
            grid.append({
                "id": zone["id"] if zone else None,
                "x": x,
                "y": y,
                "z": level,
                "configured": zone is not None,
                "has_sensor": level > 0,
            })

    return sorted(grid, key=lambda cell: (cell["y"], cell["x"]))


def calculate_summary(zones: list[dict]) -> dict:
    """Calculate every dashboard metric from the configured zone list."""
    grid_cells = 1 + 3 * GRID_RADIUS * (GRID_RADIUS + 1)
    sensors = [zone for zone in zones if zone["z"] in (1, 2, 3, 4, 5)]
    monitored = [zone for zone in zones if zone["z"] in (1, 2, 3, 4)]
    fire = [zone for zone in zones if zone["z"] == 4]
    fire_risk = [zone for zone in zones if zone["z"] in (2, 3)]
    failures = [zone for zone in zones if zone["z"] == 5]

    return {
        "grid_cells": grid_cells,
        "configured_zones": len(zones),
        "sensor_zones": len(sensors),
        "monitored_zones": len(monitored),
        "unmonitored_zones": grid_cells - len(monitored),
        "no_equipment_zones": grid_cells - len(sensors),
        "monitored_area_m2": len(monitored) * CELL_AREA_M2,
        "fire_zones": len(fire),
        "risk_zones": len(fire_risk),
        "sensor_failure_zones": len(failures),
        "cell_area_m2": CELL_AREA_M2,
        "grid_radius": GRID_RADIUS,
    }


class ForestWatchHandler(SimpleHTTPRequestHandler):
    """Serve the frontend and provide the Forest Watch REST API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 1_000_000:
            raise ValueError("The request must contain JSON (maximum size: 1 MB).")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/api/health":
            return self.send_json(200, {"ok": True, "service": "Forest Watch API", "version": "1.2"})

        if path == "/api/config":
            return self.send_json(200, {
                "home": HOME,
                "cell_area_m2": CELL_AREA_M2,
                "grid_radius": GRID_RADIUS,
                "levels": LEVEL_NAMES,
            })

        if path in ("/api/zones", "/api/cells"):
            zones = get_zones()
            grid = build_grid(zones)
            return self.send_json(200, {
                "zones": zones,
                "count": len(zones),
                "grid": grid,
                "summary": calculate_summary(zones),
            })

        if path == "/api/grid":
            zones = get_zones()
            return self.send_json(200, {
                "grid": build_grid(zones),
                "summary": calculate_summary(zones),
            })

        if path == "/api/summary":
            return self.send_json(200, calculate_summary(get_zones()))

        if path == "/api":
            return self.send_json(200, {
                "service": "Forest Watch API",
                "endpoints": [
                    "GET /api/health",
                    "GET /api/config",
                    "GET /api/zones",
                    "GET /api/grid",
                    "GET /api/summary",
                    "POST /api/zones",
                    "PUT /api/zones",
                ],
            })

        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/zones", "/api/cells"):
            return self.send_json(404, {"error": "Endpoint not found."})

        try:
            zone = normalize_zone(self.read_json_body())
            with LOCK:
                zones = get_zones()
                zones = [item for item in zones if (item["x"], item["y"]) != (zone["x"], zone["y"])]
                zones = unique_zones(zones + [zone])
                write_zones(zones)
            return self.send_json(200, {
                "ok": True,
                "updated_zone": zone,
                "zones": zones,
                "summary": calculate_summary(zones),
            })
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return self.send_json(400, {"error": str(error)})

    def do_PUT(self):
        path = urlparse(self.path).path
        if path not in ("/api/zones", "/api/cells"):
            return self.send_json(404, {"error": "Endpoint not found."})

        try:
            payload = self.read_json_body()
            raw_zones = payload.get("zones", payload.get("cells")) if isinstance(payload, dict) else payload
            if not isinstance(raw_zones, list):
                raise ValueError("Expected a JSON array in the 'zones' field.")
            zones = unique_zones([normalize_zone(zone) for zone in raw_zones])
            with LOCK:
                write_zones(zones)
            return self.send_json(200, {
                "ok": True,
                "count": len(zones),
                "zones": zones,
                "summary": calculate_summary(zones),
            })
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return self.send_json(400, {"error": str(error)})

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")


def main():
    DATA_DIR.mkdir(exist_ok=True)
    zones = load_zones()

    server = ThreadingHTTPServer((HOST, PORT), ForestWatchHandler)
    print("=" * 58)
    print(" FOREST WATCH — server is running")
    print(f" Website:      http://localhost:{PORT}")
    print(f" API:          http://localhost:{PORT}/api")
    print(f" Zones:        {len(zones)} entries in {ZONES_FILE}")
    print(f" Grid:         {1 + 3 * GRID_RADIUS * (GRID_RADIUS + 1)} hexagons")
    print(f" HOME:         {HOME['lat']}, {HOME['lon']}")
    print(f" Cell area:    {CELL_AREA_M2:,} m² / hexagon")
    print(" Stop server:  Ctrl+C")
    print("=" * 58)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
