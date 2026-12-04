import json
import threading
from dataclasses import replace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from backend.api import serve
from backend.message import FORMAT
from backend.service import Backend
from backend.storage import Storage

HOME = (50.0645, 19.9074)           # to samo co w conftest.py


def start(settings):
    """Serwer z pustą bazą w pamięci, w osobnym wątku."""
    backend = Backend(settings, Storage(":memory:"))
    httpd = serve(backend)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return backend, httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


@pytest.fixture
def api(settings):
    backend, httpd, base = start(settings)
    yield backend, base
    httpd.shutdown()


def get(url):
    try:
        with urlopen(url) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()


def post(url, body):
    request = Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return get(request)


def test_install_node_and_see_fire_on_map(api):
    backend, base = api
    status, body = post(f"{base}/api/nodes", {"node_id": 7, "lat": HOME[0], "lon": HOME[1]})
    assert status == 200 and json.loads(body)["x"] == 0
    backend.on_packet(FORMAT.pack(7, 0xFFFF, 1, 250, 1, 0, 6000, 3700, 0))

    zones = json.loads(get(f"{base}/api/zones")[1])
    assert zones["zones"] == [{"id": "N07", "x": 0, "y": 0, "z": 4}]
    assert zones["summary"]["fire_zones"] == 1 and len(zones["grid"]) == 127
    assert json.loads(get(f"{base}/api/nodes/7")[1])["last_reading"]["temp_c"] == 60.0


def test_endpoints_used_by_frontend(api):
    _, base = api
    for path in ("/api/health", "/api/config", "/api/zones", "/api/grid", "/api/summary",
                 "/", "/style.css", "/src/main.js"):
        assert get(base + path)[0] == 200, path


def test_bad_requests(api):
    _, base = api
    assert get(f"{base}/api/nodes/99")[0] == 404
    assert post(f"{base}/api/nodes", {"node_id": 7})[0] == 400
    assert post(f"{base}/api/nodes", {"node_id": 7, "lat": HOME[0] + 1, "lon": HOME[1]})[0] == 400


def test_does_not_serve_other_files(api):
    _, base = api
    for path in ("/settings.yaml", "/server.py", "/data/zones.json", "/src/../settings.yaml"):
        assert get(base + path)[0] == 404, path


def test_serves_only_page_files(settings, tmp_path):
    for name in ("index.html", "style.css", "src/main.js", "other.js"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("x")
    _, httpd, base = start(replace(settings, frontend_dir=str(tmp_path)))
    try:
        assert get(base + "/src/main.js")[0] == 200
        assert get(base + "/other.js")[0] == 404
        assert get(base + "/src/../other.js")[0] == 404     # obejście przez ../
    finally:
        httpd.shutdown()
