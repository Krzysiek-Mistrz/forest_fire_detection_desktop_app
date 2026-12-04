"""Poziom zagrożenia węzła: 1-5, takie same numery jak na mapie Mateusza."""

from dataclasses import dataclass

OK = 1          # zielony: w porządku
MODERATE = 2    # żółty: umiarkowane ryzyko
ELEVATED = 3    # pomarańczowy: podwyższone ryzyko
FIRE = 4        # czerwony: pożar
FAILURE = 5     # niebieski: awaria albo cisza

# Kilka węzłów w jednym sześciokącie: mapa pokazuje poziom z najwyższym priorytetem.
# Awaria ma najniższy, bo jeśli obok działa sprawny węzeł, strefa jest dalej pilnowana.
PRIORITY = {FIRE: 5, ELEVATED: 4, MODERATE: 3, OK: 2, FAILURE: 1}


@dataclass(frozen=True)
class Reading:
    received_at: float          # czas odbioru w sekundach (time.time())
    smoke: bool
    flame: bool                 # którykolwiek z 4 czujników płomienia
    temp_c: float | None
    errors: int


@dataclass(frozen=True)
class Thresholds:
    """Progi z sekcji rules w settings.yaml."""
    elevated_temp_c: float
    fire_temp_c: float
    flame_confirm_s: float
    fire_hold_s: float
    offline_after_s: float


def reading_level(cur: Reading, prev: Reading | None, limits: Thresholds) -> tuple[int, str]:
    """Poziom jednego raportu i powód. prev to poprzedni raport tego samego węzła."""
    hot = cur.temp_c is not None and cur.temp_c >= limits.fire_temp_c
    warm = cur.temp_c is not None and cur.temp_c >= limits.elevated_temp_c
    flame_twice = (cur.flame and prev is not None and prev.flame
                   and cur.received_at - prev.received_at <= limits.flame_confirm_s)

    if cur.smoke and cur.flame:
        return FIRE, "dym i płomień"
    if cur.smoke and hot:
        return FIRE, f"dym i {cur.temp_c:.0f} °C"
    if flame_twice:
        return FIRE, "płomień w dwóch raportach"
    if cur.smoke:
        return ELEVATED, "dym"
    if cur.flame:
        return ELEVATED, "płomień"
    if warm:
        return MODERATE, f"{cur.temp_c:.0f} °C"
    if cur.errors:
        return FAILURE, "błąd czujnika"
    return OK, "w porządku"


def node_level(readings: list[Reading], now: float, limits: Thresholds) -> tuple[int, str]:
    """Poziom węzła z jego ostatnich raportów (od najstarszego do najnowszego)."""
    if not readings:
        return FAILURE, "brak wiadomości"

    recent_fire = None
    prev = None
    for cur in readings:
        level, reason = reading_level(cur, prev, limits)
        # pożar trzyma się fire_hold_s, także gdy węzeł potem zamilkł (mógł spłonąć)
        if level == FIRE and now - cur.received_at <= limits.fire_hold_s:
            recent_fire = (level, reason)
        prev = cur

    if recent_fire:
        return recent_fire
    if now - readings[-1].received_at > limits.offline_after_s:
        return FAILURE, "brak wiadomości"
    return level, reason            # poziom najnowszego raportu
