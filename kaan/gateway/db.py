"""SQLite store for the gateway - the data model from the design deck.

Eight design tables (SITE, ASSET, TARIFF, NODE, PRODUCTION, READING_ENERGY,
READING_HEALTH, EVENT) plus ALERT. EVENT is the M&V ledger. Everything lives
in one file on the gateway; nothing needs the internet.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS site (site_id TEXT PRIMARY KEY, name TEXT, cluster TEXT, epoch TEXT, config TEXT);
CREATE TABLE IF NOT EXISTS asset (asset_id TEXT PRIMARY KEY, site_id TEXT, name TEXT, type TEXT, rated_kw REAL,
    critical INTEGER, panel TEXT, rpm REAL, bearing TEXT);
CREATE TABLE IF NOT EXISTS tariff (site_id TEXT, window TEXT, start_min INTEGER, end_min INTEGER, rs_per_kwh REAL);
CREATE TABLE IF NOT EXISTS node (node_id TEXT PRIMARY KEY, asset_id TEXT, kind TEXT);
CREATE TABLE IF NOT EXISTS production (t INTEGER, line TEXT, units REAL);
CREATE TABLE IF NOT EXISTS reading_energy (t INTEGER, asset_id TEXT, kw REAL, kwh REAL, pf REAL);
CREATE TABLE IF NOT EXISTS reading_health (t INTEGER, asset_id TEXT, vel_rms REAL, temp_c REAL, vel_1x REAL,
    vel_2x REAL, acc_rms REAL, hf_rms REAL, kurtosis REAL, bpfo REAL, bpfi REAL, bsf REAL, battery_mv INTEGER,
    zone TEXT, health REAL, anomaly REAL);
CREATE TABLE IF NOT EXISTS event (id INTEGER PRIMARY KEY, asset_id TEXT, cause TEXT, alert_id INTEGER,
    t_start INTEGER, t_end INTEGER, kw_metered REAL, minutes REAL, kwh_saved REAL, rupees_saved REAL,
    kg_co2 REAL, method TEXT, evidence TEXT, prev_hash TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS alert (id INTEGER PRIMARY KEY, kind TEXT, asset_id TEXT, t_raised INTEGER,
    status TEXT, severity TEXT, params TEXT, ack_by TEXT, ack_t INTEGER);
CREATE INDEX IF NOT EXISTS ix_re ON reading_energy (asset_id, t);
CREATE INDEX IF NOT EXISTS ix_rh ON reading_health (asset_id, t);
"""


class DB:
    def __init__(self, path: str, fresh: bool = True):
        if fresh and path != ":memory:" and os.path.exists(path):
            os.remove(path)
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=OFF")
        self.con.executescript(SCHEMA)
        self.lock = threading.Lock()
        self._energy: list[tuple] = []
        self._pending = 0

    def write_site(self, site) -> None:
        with self.lock:
            self.con.execute("INSERT OR REPLACE INTO site VALUES (?,?,?,?,?)",
                             (site.id, site.name, site.cluster, site.epoch, json.dumps(site.to_dict(), default=str)))
            for a in site.assets:
                self.con.execute("INSERT OR REPLACE INTO asset VALUES (?,?,?,?,?,?,?,?,?)",
                                 (a.id, site.id, a.name, a.kind, a.rated_kw, int(a.critical), a.panel, a.rpm, a.bearing))
                self.con.execute("INSERT OR REPLACE INTO node VALUES (?,?,?)", (f"{a.panel}:{a.id}", a.id, "panel"))
                if a.critical:
                    self.con.execute("INSERT OR REPLACE INTO node VALUES (?,?,?)", (f"HN-{a.id}", a.id, "health"))
            t = site.tariff
            self.con.execute("DELETE FROM tariff WHERE site_id=?", (site.id,))
            self.con.execute("INSERT INTO tariff VALUES (?,?,?,?,?)", (site.id, "base", 0, 1440, t.base))
            for a, b in t.peak_windows:
                self.con.execute("INSERT INTO tariff VALUES (?,?,?,?,?)", (site.id, "peak", a, b, t.base + t.peak_adder))
            self.con.commit()

    def add_energy(self, rows: list[tuple]) -> None:
        self._energy.extend(rows)
        if len(self._energy) >= 3000:
            self.flush()

    def flush(self) -> None:
        with self.lock:
            if self._energy:
                self.con.executemany("INSERT INTO reading_energy VALUES (?,?,?,?,?)", self._energy)
                self._energy = []
            self.con.commit()

    def insert_health(self, row: tuple) -> None:
        with self.lock:
            self.con.execute("INSERT INTO reading_health VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)

    def insert_production(self, t: int, line: str, units: float) -> None:
        with self.lock:
            self.con.execute("INSERT INTO production VALUES (?,?,?)", (t, line, units))

    def insert_event(self, r: dict) -> None:
        with self.lock:
            self.con.execute("INSERT INTO event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (r["id"], r["asset_id"], r["cause"], r["alert_id"], r["t_start"], r["t_end"],
                              r["kw_metered"], r["minutes"], r["kwh_saved"], r["rupees_saved"], r["kg_co2"],
                              r["method"], json.dumps(r["evidence"], sort_keys=True), r["prev_hash"], r["hash"]))
            self.con.commit()

    def upsert_alert(self, a: dict) -> None:
        with self.lock:
            self.con.execute("INSERT OR REPLACE INTO alert VALUES (?,?,?,?,?,?,?,?,?)",
                             (a["id"], a["kind"], a["asset_id"], a["t_raised"], a["status"], a["severity"],
                              json.dumps(a["params"], default=float), a.get("ack_by"), a.get("ack_t")))

    def close(self) -> None:
        self.flush()
        self.con.close()
