"""HTTP: API dla frontendu (te same adresy, których używa src/api.js) i pliki strony."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import hex_map
from .service import Backend

log = logging.getLogger("backend.api")
NODE_PATH = re.compile(r"^/api/nodes/(\d{1,5})$")      # np. /api/nodes/7
CONTENT_TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
MAX_BODY = 10_000                                       # największe przyjmowane zapytanie POST, w bajtach


def make_handler(backend: Backend, frontend_dir: Path):
    """Zwraca klasę, która obsługuje zapytania.

    Serwer sam tworzy jej obiekt przy każdym zapytaniu i nie da się mu nic przekazać,
    dlatego klasa jest zdefiniowana w funkcji: stąd widzi backend i ustawienia.
    """
    settings = backend.settings
    root = frontend_dir.resolve()
    pages = (root / "index.html", root / "style.css")   # strona to tylko te pliki i folder src/
    scripts = root / "src"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlparse(self.path).path             # adres bez ?parametrów
            if path == "/api/health":
                return self._json(200, {"ok": True, "service": "Forest Watch API",
                                        "dongle_connected": backend.dongle_connected})
            if path == "/api/config":
                return self._json(200, {"home": {"lat": settings.home_lat, "lon": settings.home_lon},
                                        "cell_area_m2": settings.cell_area_m2, "grid_radius": settings.grid_radius,
                                        "levels": hex_map.LEVEL_NAMES})
            if path == "/api/zones":
                zones = backend.zones()
                return self._json(200, {
                    "zones": zones,
                    "count": len(zones),
                    "grid": hex_map.build_grid(zones, settings.grid_radius),
                    "summary": hex_map.summary(zones, settings.grid_radius, settings.cell_area_m2),
                })
            if path == "/api/grid":
                zones = backend.zones()
                return self._json(200, {
                    "grid": hex_map.build_grid(zones, settings.grid_radius),
                    "summary": hex_map.summary(zones, settings.grid_radius, settings.cell_area_m2),
                })
            if path == "/api/summary":
                zones = backend.zones()
                return self._json(200, hex_map.summary(zones, settings.grid_radius, settings.cell_area_m2))
            match = NODE_PATH.match(path)
            if match:
                node = backend.node(int(match[1]))      # match[1]: numer z adresu
                if node is None:
                    return self._json(404, {"error": "Nie ma takiego węzła."})
                return self._json(200, node)
            return self._static(path)

        def do_POST(self):
            if urlparse(self.path).path != "/api/nodes":
                return self._json(404, {"error": "Nie ma takiego adresu."})
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= MAX_BODY:
                    raise ValueError("puste albo za duże zapytanie")
                body = json.loads(self.rfile.read(length))
                node = backend.register_node(int(body["node_id"]), float(body["lat"]), float(body["lon"]), body.get("name"))
            except (KeyError, TypeError, ValueError, OverflowError) as error:   # brak pola, zły typ, zła liczba
                return self._json(400, {"error": f"Złe dane: {error}"})
            return self._json(200, node)

        def _static(self, path):
            """Tylko pliki strony: index.html, style.css i src/. Reszta repo nie wychodzi na zewnątrz."""
            name = "index.html" if path == "/" else path.lstrip("/")
            file = (root / name).resolve()              # pełna ścieżka, już bez ../
            allowed = file in pages or scripts in file.parents
            if not allowed or file.suffix not in CONTENT_TYPES or not file.is_file():
                return self._json(404, {"error": "Nie ma takiego pliku."})
            self._send(200, file.read_bytes(), CONTENT_TYPES[file.suffix])

        def _json(self, status, payload):
            self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json")

        def _send(self, status, data, content_type):
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")   # przeglądarka zawsze pyta o świeże dane
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):
            log.debug(fmt, *args)                       # bez linijki w konsoli przy każdym zapytaniu

    return Handler


def serve(backend: Backend) -> ThreadingHTTPServer:
    """Tworzy serwer na adresie z settings.yaml; każde zapytanie obsługuje w osobnym wątku."""
    settings = backend.settings
    handler = make_handler(backend, Path(settings.frontend_dir))
    return ThreadingHTTPServer((settings.server_host, settings.server_port), handler)
