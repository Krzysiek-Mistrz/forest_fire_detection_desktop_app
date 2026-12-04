"""SQLite: zainstalowane węzły i pomiary. Wywoływać tylko pod blokadą z service.py."""

import sqlite3
from pathlib import Path

from .message import Message

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    node_id      INTEGER PRIMARY KEY,
    name         TEXT    NOT NULL,
    lat          REAL    NOT NULL,
    lon          REAL    NOT NULL,
    x            INTEGER NOT NULL,
    y            INTEGER NOT NULL,
    installed_at REAL    NOT NULL
);
CREATE TABLE IF NOT EXISTS readings (
    id          INTEGER PRIMARY KEY,
    node_id     INTEGER NOT NULL,
    seq         INTEGER NOT NULL,
    received_at REAL    NOT NULL,
    smoke       INTEGER NOT NULL,
    flame_mask  INTEGER NOT NULL,
    temp_c      REAL,
    battery_mv  INTEGER,
    errors      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS readings_by_node ON readings (node_id, received_at);
"""


class Storage:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)       # np. folder data/
        self._db = sqlite3.connect(path, check_same_thread=False)  # używana z kilku wątków, pod blokadą
        self._db.row_factory = sqlite3.Row                         # wiersz jak słownik: row["temp_c"]
        self._db.executescript(SCHEMA)                             # tworzy tabele, jeśli ich nie ma

    def add_reading(self, msg: Message, received_at: float) -> None:
        with self._db:                                             # transakcja: zapisze całość albo nic
            self._db.execute(
                "INSERT INTO readings (node_id, seq, received_at, smoke, flame_mask, temp_c, battery_mv, errors)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (msg.node_id, msg.seq, received_at, int(msg.smoke), msg.flame_mask, msg.temp_c, msg.battery_mv, msg.errors),
            )

    def save_node(self, node_id: int, name: str, lat: float, lon: float, x: int, y: int, installed_at: float) -> None:
        """Ponowna instalacja tego samego węzła nadpisuje stary wpis."""
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO nodes (node_id, name, lat, lon, x, y, installed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (node_id, name, lat, lon, x, y, installed_at),
            )

    def nodes(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM nodes ORDER BY node_id").fetchall()

    def node(self, node_id: int) -> sqlite3.Row | None:
        return self._db.execute("SELECT * FROM nodes WHERE node_id = ?", (node_id,)).fetchone()

    def readings(self, node_id: int, since: float) -> list[sqlite3.Row]:
        """Pomiary węzła od czasu `since`, od najstarszego do najnowszego."""
        return self._db.execute(
            "SELECT * FROM readings WHERE node_id = ? AND received_at >= ? ORDER BY received_at",
            (node_id, since),
        ).fetchall()

    def last_reading(self, node_id: int) -> sqlite3.Row | None:
        return self._db.execute(
            "SELECT * FROM readings WHERE node_id = ? ORDER BY received_at DESC LIMIT 1", (node_id,)
        ).fetchone()
