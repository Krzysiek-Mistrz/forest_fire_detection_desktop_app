"""Odbiór z dongla przez USB (pyserial) w osobnym wątku."""

import glob
import logging
import threading
import time

import serial

log = logging.getLogger("backend.dongle")
GAP_S = 0.02            # tyle ciszy po bajtach = koniec pakietu
RETRY_S = 5             # co tyle sekund próbujemy znowu, gdy dongla nie ma


def find_port(setting: str) -> str:
    """auto: dongle Waveshare (USB 1a86) albo /dev/ttyACM0, jak w tools/receiver.py. Działa tylko na Linuksie."""
    if setting != "auto":
        return setting
    found = sorted(glob.glob("/dev/serial/by-id/usb-1a86_*"))
    return found[0] if found else "/dev/ttyACM0"


def packets(ser):
    """Dzieli strumień bajtów na pakiety po przerwie (nie po znaku nowej linii)."""
    buf = b""
    while True:
        chunk = ser.read(256)        # czeka najwyżej GAP_S
        if chunk:
            buf += chunk
        elif buf:                    # cisza po bajtach: pakiet się skończył
            yield buf
            buf = b""


class DongleReader(threading.Thread):
    def __init__(self, port: str, baud_rate: int, on_packet, on_status):
        super().__init__(name="dongle", daemon=True)    # daemon: wątek kończy się razem z programem
        self.port = port
        self.baud_rate = baud_rate
        self.on_packet = on_packet      # wołane z każdym pakietem (bytes)
        self.on_status = on_status      # wołane z True/False, gdy dongle się podłączy albo zniknie

    def run(self) -> None:
        """To robi wątek po DongleReader(...).start()."""
        while True:
            try:
                with serial.Serial(find_port(self.port), self.baud_rate, timeout=GAP_S) as ser:
                    log.info("dongle podłączony: %s", ser.port)
                    self.on_status(True)
                    for packet in packets(ser):
                        try:
                            self.on_packet(packet)
                        except Exception:       # błąd przy jednym pakiecie nie może zatrzymać odbioru
                            log.exception("błąd przy obsłudze pakietu")
            except serial.SerialException as error:
                self.on_status(False)
                log.warning("dongle niedostępny (%s), ponawiam za %d s", error, RETRY_S)
                time.sleep(RETRY_S)
