"""Łączy wszystko: wiadomości z dongla, instalację węzłów i stan dla mapy."""

import logging
import threading
import time

from . import hex_map, rules
from .config import Settings
from .message import PC_NODE_ID, decode
from .storage import Storage

log = logging.getLogger("backend")
DUPLICATE_WINDOW_S = 120        # ta sama wiadomość może dojść dwiema drogami sieci mesh


class Backend:
    def __init__(self, settings: Settings, storage: Storage, clock=time.time):
        self.settings = settings
        self.storage = storage
        self.clock = clock                      # w testach udawany zegar
        self.dongle_connected = False
        self._lock = threading.Lock()           # dongle i strona wołają nas z różnych wątków
        self._seen: dict[tuple[int, int], float] = {}   # (węzeł, seq) → kiedy przyszła

    def on_packet(self, data: bytes) -> None:
        """Wołane z dongle.py dla każdego pakietu."""
        msg = decode(data)
        if msg is None:
            log.warning("pominięty pakiet (%d B): %s", len(data), data.hex(" "))
            return
        now = self.clock()
        key = (msg.node_id, msg.seq)
        with self._lock:
            # zapominamy wiadomości starsze niż DUPLICATE_WINDOW_S
            self._seen = {k: seen_at for k, seen_at in self._seen.items() if now - seen_at < DUPLICATE_WINDOW_S}
            if key in self._seen:
                return                          # ta sama wiadomość przyszła drugą drogą
            self._seen[key] = now
            self.storage.add_reading(msg, now)

    def set_dongle_status(self, connected: bool) -> None:
        self.dongle_connected = connected

    def register_node(self, node_id: int, lat: float, lon: float, name: str | None = None) -> dict:
        """Instalacja: numer węzła z kodu QR i GPS z telefonu."""
        settings = self.settings
        if not 0 < node_id < PC_NODE_ID:
            raise ValueError("numer węzła musi być od 1 do 65534")
        x, y = hex_map.latlon_to_hex(lat, lon, settings.home_lat, settings.home_lon, settings.cell_area_m2)
        if not hex_map.in_grid(x, y, settings.grid_radius):
            raise ValueError("ta pozycja jest poza siatką mapy")
        if not name:
            name = f"N{node_id:02d}"            # np. N07
        with self._lock:
            self.storage.save_node(node_id, name, lat, lon, x, y, self.clock())
        return {"node_id": node_id, "name": name, "x": x, "y": y}

    def zones(self) -> list[dict]:
        """Strefy z węzłami dla mapy, w formacie {id, x, y, z} jak INITIAL_ZONES Mateusza."""
        now = self.clock()
        cells: dict[tuple[int, int], dict] = {}
        with self._lock:
            for node in self.storage.nodes():
                level, _reason = self._level(node["node_id"], now)
                position = (node["x"], node["y"])
                shown = cells.get(position)     # węzeł, który ten sześciokąt już pokazuje
                if shown is None or rules.PRIORITY[level] > rules.PRIORITY[shown["z"]]:
                    cells[position] = {"id": node["name"], "x": node["x"], "y": node["y"], "z": level}
        return list(cells.values())

    def node(self, node_id: int) -> dict | None:
        """Stan jednego węzła, np. po kliknięciu na mapie."""
        now = self.clock()
        with self._lock:
            node = self.storage.node(node_id)
            if node is None:
                return None
            level, reason = self._level(node_id, now)
            last = self.storage.last_reading(node_id)

        last_reading = None                     # None: zainstalowany, ale jeszcze nic nie przysłał
        if last is not None:
            last_reading = {
                "seconds_ago": round(now - last["received_at"]),
                "smoke": bool(last["smoke"]),
                "flames": [bool(last["flame_mask"] >> i & 1) for i in range(4)],   # bity 0-3: 4 czujniki
                "temp_c": last["temp_c"],
                "battery_mv": last["battery_mv"],
                "errors": last["errors"],
            }
        return {"node_id": node_id, "name": node["name"], "x": node["x"], "y": node["y"],
                "z": level, "reason": reason, "last_reading": last_reading}

    def _level(self, node_id: int, now: float) -> tuple[int, str]:
        """Poziom węzła z jego pomiarów z ostatnich minut."""
        limits = self.settings.rules
        # Tyle historii wystarczy: pożar trzyma się fire_hold_s, awaria przychodzi po offline_after_s,
        # a „płomień w dwóch raportach” potrzebuje jeszcze raportu sprzed flame_confirm_s.
        since = now - max(limits.fire_hold_s, limits.offline_after_s) - limits.flame_confirm_s
        readings = [
            rules.Reading(received_at=row["received_at"], smoke=bool(row["smoke"]),
                          flame=row["flame_mask"] != 0, temp_c=row["temp_c"], errors=row["errors"])
            for row in self.storage.readings(node_id, since)
        ]
        return rules.node_level(readings, now, limits)
