"""Start całości: pixi run app (czyli python -m backend).

Inny plik ustawień, np. do prób na innym porcie: python -m backend moje-ustawienia.yaml
"""

import logging
import sys

from .api import serve
from .config import load_settings
from .dongle import DongleReader
from .service import Backend
from .storage import Storage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
log = logging.getLogger("backend")

settings_file = sys.argv[1] if len(sys.argv) > 1 else "settings.yaml"
settings = load_settings(settings_file)
backend = Backend(settings, Storage(settings.db_path))

# odbiór z dongla w tle (osobny wątek); każdy pakiet trafia do backend.on_packet
DongleReader(settings.port, settings.baud_rate, backend.on_packet, backend.set_dongle_status).start()

server = serve(backend)
host, port = server.server_address
log.info("strona i API: http://%s:%d", host, port)
try:
    server.serve_forever()      # obsługuje stronę i API, aż wciśniesz Ctrl+C
except KeyboardInterrupt:
    log.info("zatrzymano (Ctrl+C)")
