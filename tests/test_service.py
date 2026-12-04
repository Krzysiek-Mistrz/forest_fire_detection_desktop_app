from dataclasses import replace

import pytest

import server                       # frontend Mateusza: sprawdzamy, że przyjmie nasze strefy
from backend.dongle import packets
from backend.message import FORMAT
from backend.service import Backend
from backend.storage import Storage

HOME = (50.0645, 19.9074)           # to samo co w conftest.py


class Clock:
    """Udawany zegar: test sam przesuwa czas (backend.clock.now += 30)."""
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def backend(settings):
    return Backend(settings, Storage(":memory:"), Clock())


def packet(node, seq, smoke=0, flame=0, temp=2100):
    return FORMAT.pack(node, 0xFFFF, seq, 250, smoke, flame, temp, 3700, 0)


def test_fire_report_makes_zone_red(backend):
    backend.register_node(7, *HOME)                 # węzeł w środku mapy
    backend.on_packet(packet(7, 1))
    assert backend.zones() == [{"id": "N07", "x": 0, "y": 0, "z": 1}]
    backend.clock.now += 30
    backend.on_packet(packet(7, 2, smoke=1, temp=6000))
    assert backend.zones()[0]["z"] == 4
    assert backend.node(7)["reason"] == "dym i 60 °C"


def test_installed_node_without_reports(backend):
    backend.register_node(7, *HOME)
    node = backend.node(7)
    assert node["last_reading"] is None and node["reason"] == "brak wiadomości"


def test_short_silence_is_not_failure(settings):
    # pożar trzyma się krócej niż czas do awarii: ostatni raport i tak musi się liczyć
    limits = replace(settings.rules, fire_hold_s=60, flame_confirm_s=30, offline_after_s=180)
    backend = Backend(replace(settings, rules=limits), Storage(":memory:"), Clock())
    backend.register_node(7, *HOME)
    backend.on_packet(packet(7, 1))
    backend.clock.now += 120                        # 120 s ciszy, awaria dopiero po 180 s
    assert backend.zones()[0]["z"] == 1


def test_duplicate_from_mesh_is_ignored(backend):
    backend.register_node(7, *HOME)
    backend.on_packet(packet(7, 1))
    backend.on_packet(packet(7, 1))
    assert len(backend.storage.readings(7, 0)) == 1


def test_worst_node_wins_in_one_hexagon(backend):
    backend.register_node(1, *HOME)
    backend.register_node(2, *HOME)
    backend.on_packet(packet(1, 1))
    backend.on_packet(packet(2, 1, smoke=1))
    assert [zone["z"] for zone in backend.zones()] == [3]


def test_uninstalled_node_is_not_on_map(backend):
    backend.on_packet(packet(9, 1))
    assert backend.zones() == []


def test_position_outside_map_is_rejected(backend):
    with pytest.raises(ValueError):
        backend.register_node(5, HOME[0] + 1, HOME[1])      # ok. 111 km na północ


def test_zones_fit_mateusz_frontend(backend):
    backend.register_node(7, *HOME)
    backend.on_packet(packet(7, 1, smoke=1, temp=6000))
    zones = [server.normalize_zone(zone) for zone in backend.zones()]
    assert server.calculate_summary(zones)["fire_zones"] == 1
    assert len(server.build_grid(zones)) == 127


def test_packets_split_on_silence():
    class FakeSerial:
        def __init__(self, chunks):
            self.chunks = list(chunks)

        def read(self, size):
            return self.chunks.pop(0)           # b"" = przez chwilę nic nie przyszło

    stream = packets(FakeSerial([b"\x01\x02", b"\x03", b"", b"\x0a\x0b", b""]))
    assert next(stream) == b"\x01\x02\x03"
    assert next(stream) == b"\x0a\x0b"
