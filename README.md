# Forest Watch — forest monitoring prototype

A lightweight prototype built with HTML, CSS, JavaScript, and a Python REST API. The backend uses only the Python standard library. Flask, FastAPI, and additional `pip` packages are not required.

## Run on Windows

1. Extract the complete `hexgrid-app` folder.
2. Run `start.bat`, or open PowerShell in the project folder and run:

   ```powershell
   py server.py
   ```

3. Open <http://localhost:8000> in your browser.
4. Stop the server with `Ctrl+C`.

If `py` is not recognized, install Python 3 from <https://www.python.org/downloads/>. Do not open `index.html` directly; the application uses JavaScript modules and the REST API.

## Project structure

```text
hexgrid-app/
├── index.html          # Page structure and dashboard UI
├── style.css           # Application styling
├── server.py           # Zone configuration, REST API, and web server
├── start.bat           # Windows startup script
├── README.md
├── data/
│   ├── zones.json      # Persisted zone entries (created automatically)
│   └── app_state.json  # Data schema version and migration marker
└── src/
    ├── main.js         # Main frontend application logic
    ├── hex-map.js      # Hexagonal grid generation and Leaflet rendering
    └── api.js          # REST API client
```

## Grid and status levels

The backend generates a complete grid of 127 hexagons (`GRID_RADIUS = 6`). Every cell is white by default and represents a location without installed equipment. Entries in `INITIAL_ZONES` override the default state at the matching `x/y` position.

| Level | Color | Meaning |
|---:|---|---|
| 0 | White | No equipment installed |
| 1 | Green | Sensor online; no fire risk detected |
| 2 | Yellow | Moderate fire risk |
| 3 | Orange | Elevated fire risk |
| 4 | Red | Fire detected |
| 5 | Blue | Sensor/device failure |

A level 5 zone is a known sensor location, but it is excluded from the monitored area because the device is not currently operational. Level 0 cells are not equipped and are not counted as monitored.

## Where to edit the data

The configuration is at the top of `server.py`:

```python
HOME = {"lat": 50.0645, "lon": 19.9074}
CELL_AREA_M2 = 1_000_000  # Area represented by one hexagon
GRID_RADIUS = 6           # Grid radius, measured in hexagon steps

INITIAL_ZONES = [
    {"id": "S01", "x": 0, "y": 0, "z": 1},
    {"id": "S02", "x": 1, "y": 0, "z": 2},
]
```

For normal development, edit `INITIAL_ZONES`. Each record describes one named zone or sensor location:

```python
{"id": "S11", "x": 3, "y": -2, "z": 4}
```

This means zone `S11`, at axial grid position `(3, -2)`, has level `4` (fire detected). The `x/y` values are hexagonal axial coordinates relative to `HOME`; they are not latitude/longitude values.

The project currently includes 35 demo entries. On first startup, these are copied to `data/zones.json`. API updates are persisted in that file. When migrating an older installation, new demo entries are added while preserving saved values at existing positions. To restore the original demo data, stop the server and delete `data/zones.json` and `data/app_state.json`.

## Dashboard calculations

All metrics are calculated by `calculate_summary()` in `server.py`:

- **Grid cells:** 127 for `GRID_RADIUS = 6`.
- **Installed sensors:** zones with levels 1–5, including failed devices.
- **Monitored zones:** zones with levels 1–4.
- **Monitored area:** monitored zone count multiplied by `CELL_AREA_M2`.
- **Fire zones:** zones with `z == 4`.
- **Fire-risk zones:** zones with `z == 2` or `z == 3`.
- **Device failures:** zones with `z == 5`; these are excluded from monitored area.
- **Cells without equipment:** total grid cells minus installed sensor locations.

With the default demo data, the grid contains 127 cells, 34 configured sensor locations, 31 monitored zones (31 km²), 5 fire zones, 15 fire-risk zones, and 3 device failures. One configured example uses level 0 to explicitly show a location without equipment.

## REST API

The server listens at `http://localhost:8000` by default.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Server health and version |
| GET | `/api/config` | HOME location, cell area, grid radius, and level names |
| GET | `/api/zones` | Configured zones, full grid, and summary |
| GET | `/api/grid` | Full 127-cell grid and summary |
| GET | `/api/summary` | Dashboard statistics |
| POST | `/api/zones` | Add or update one zone by `x/y` position |
| PUT | `/api/zones` | Replace the complete zone array |

The legacy `/api/cells` path is still available as an alias for `/api/zones`.

### PowerShell examples

Fetch dashboard statistics:

```powershell
Invoke-RestMethod http://localhost:8000/api/summary
```

Fetch the full grid:

```powershell
Invoke-RestMethod http://localhost:8000/api/grid
```

Set zone S11 to level 4 (fire detected):

```powershell
$body = @{
  id = "S11"
  x = 3
  y = -2
  z = 4
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://localhost:8000/api/zones `
  -ContentType "application/json" `
  -Body $body
```

## Notes and limitations

- The basemap uses OpenStreetMap tiles and Leaflet from a CDN, so an internet connection is required to display the map.
- The backend binds to `127.0.0.1:8000` and is not exposed to the local network.
- The GPS conversion is a local metric approximation around HOME. A proper map projection should be used for larger regions.
- This is a demonstration prototype with sample data. It is not a fire detection system and must not be used for operational decisions without real sensors, validation, and response procedures.
