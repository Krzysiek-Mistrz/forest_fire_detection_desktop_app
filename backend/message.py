"""Bajty z dongla → Message.

Ramka jak w common/mesh.h (repo embedded, gałąź main): nagłówek 7 B, potem treść.
Swój nagłówek 00 00 00 11 dongle zdejmuje sam (PortaLoRa/LoRa/LoRa_waveshare.h), więc go tu nie ma.
Treść z pomiarami (7 B) to propozycja do ustalenia z Krzysztofem i Patrykiem. Na razie węzły
wysyłają w niej tekst testowy („esp32 #5 up=10s”), który pomijamy. Gdy treść się zmieni,
zmieniasz tylko FORMAT i pola poniżej.
"""

import struct
from dataclasses import dataclass

PC_NODE_ID = 0xFFFF                     # dst w wiadomościach do komputera
NO_TEMP = -32768                        # węzeł nie zmierzył temperatury
NO_BATTERY = 0                          # węzeł nie zmierzył napięcia baterii

# src dst seq TTL (5 prosto z węzła, -1 za każdy przeskok) | dym, płomień (bity 0-3), temp. x100, bateria mV, błędy
FORMAT = struct.Struct("<HHHBBBhHB")    # little-endian, bez dopełnień: 14 B


@dataclass(frozen=True)
class Message:
    node_id: int
    seq: int
    smoke: bool
    flame_mask: int
    temp_c: float | None
    battery_mv: int | None
    errors: int


def decode(data: bytes) -> Message | None:
    """Zwraca Message albo None, gdy pakiet nie jest wiadomością z pomiarami."""
    if len(data) != FORMAT.size:
        return None
    src, dst, seq, _ttl, smoke, flame_mask, temp, battery, errors = FORMAT.unpack(data)
    if dst != PC_NODE_ID:
        return None
    return Message(
        node_id=src,
        seq=seq,
        smoke=bool(smoke),
        flame_mask=flame_mask & 0x0F,           # tylko bity 0-3: 4 czujniki płomienia
        temp_c=None if temp == NO_TEMP else temp / 100,
        battery_mv=None if battery == NO_BATTERY else battery,
        errors=errors,
    )
