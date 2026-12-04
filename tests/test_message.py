import struct

from backend.message import FORMAT, NO_TEMP, decode


def packet(node=7, seq=52, smoke=1, flame=0b0001, temp=6000, battery=3700, errors=0, dst=0xFFFF):
    return FORMAT.pack(node, dst, seq, 5, smoke, flame, temp, battery, errors)


def test_decodes_example_from_node_7():
    msg = decode(packet())
    assert (msg.node_id, msg.seq, msg.smoke, msg.flame_mask, msg.temp_c, msg.battery_mv) == (7, 52, True, 1, 60.0, 3700)


def test_rejects_wrong_length_and_text_beacon():
    assert decode(packet()[:-1]) is None
    assert decode(packet(dst=0x0003)) is None     # wiadomość do innego węzła
    beacon = struct.pack("<HHHB", 2, 0xFFFF, 1, 5) + b"esp32 #5 up=10s\r\n"     # to wysyłają węzły dziś
    assert decode(beacon) is None


def test_missing_temperature_and_battery():
    msg = decode(packet(temp=NO_TEMP, battery=0))
    assert msg.temp_c is None and msg.battery_mv is None
