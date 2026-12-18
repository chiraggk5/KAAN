"""Drives the plant twin against a gateway, minute by minute.

DirectLink calls the gateway engine in-process (fast: used by the demo and by
simulation B). HttpLink speaks the same HTTP ingest API the real nodes use.
"""
from __future__ import annotations

import base64
import json
import struct
import threading
import time
import urllib.request

from ..site import DAY
import numpy as np

from .plant import PlantTwin
from .wiring import Wiring
from .staff import Staff


class DirectLink:
    def __init__(self, engine):
        self.engine = engine

    def energy(self, t0, kw, pf):
        self.engine.ingest_energy_block(t0, kw, pf)

    def production(self, hour_start, units):
        self.engine.ingest_production(hour_start, units)

    def channels(self, t, rows):
        """Raw panel-node inputs, as the real firmware sends them; the gateway maps inputs to motors."""
        eng = self.engine
        kw = np.full(eng.A, np.nan)
        pf = np.full(eng.A, np.nan)
        with eng.lock:
            for panel, ch, w, q, p, v, a in rows:
                aid = eng.comm.observe(panel, ch, t, w, q, p, v, a)
                if aid is not None:
                    i = eng.idx[aid]
                    kw[i], pf[i] = eng.comm.to_motor(w, p)
        eng.ingest_energy_block(t, kw[None, :], pf[None, :])

    def health(self, raw: bytes, rssi=None, snr=None):
        self.engine.ingest_health_packet(raw, rssi, snr)

    def poll_alerts(self):
        return self.engine.pop_new_alerts()

    def ack(self, alert_id, by):
        self.engine.ack_alert(alert_id, by)


class HttpLink:
    """The wire protocol: what a panel node, a LoRa receiver and the ERP connector send."""

    def __init__(self, base_url: str, asset_ids: list[str]):
        self.base = base_url.rstrip("/")
        self.ids = asset_ids
        self.seen = 0

    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def energy(self, t0, kw, pf):
        rows = [{"t": int(t0 + i), "asset_id": self.ids[a], "kw": round(float(kw[i, a]), 3), "pf": round(float(pf[i, a]), 3)}
                for i in range(kw.shape[0]) for a in range(kw.shape[1])]
        self._post("/ingest/energy", {"readings": rows})

    def production(self, hour_start, units):
        self._post("/ingest/production", {"t": int(hour_start), "units": units})

    def channels(self, t, rows):
        by: dict[str, list] = {}
        for panel, ch, w, q, p, v, a in rows:
            by.setdefault(panel, []).append({"t": int(t), "ch": ch, "w": round(w, 1), "var": round(q, 1), "pf": round(p, 3),
                                             "v": round(v, 1), "a": round(a, 2)})
        for panel, rs in by.items():
            self._post("/ingest/energy", {"node": panel, "readings": rs})

    def health(self, raw: bytes, rssi=None, snr=None):
        self._post("/ingest/health", {"packet": base64.b64encode(raw).decode(), "rssi": rssi, "snr": snr})

    def poll_alerts(self):
        with urllib.request.urlopen(f"{self.base}/api/alerts?since={self.seen}&raw=1", timeout=10) as r:
            out = json.loads(r.read())["alerts"]
        if out:
            self.seen = max(a["id"] for a in out)
        return out

    def ack(self, alert_id, by):
        self._post("/api/ack", {"id": alert_id, "by": by})


class Runner:
    def __init__(self, twin: PlantTwin, link, staff: Staff | None = None, wiring: Wiring | None = None):
        self.twin, self.link = twin, link
        self.wiring = wiring                              # None: feed motor kW straight in (simulation B)
        self.staff = staff or Staff(twin, link)
        self.script: list[tuple[int, object]] = []      # (minute, callable): things that happen to the factory

    def at(self, t: int, fn) -> None:
        self.script.append((t, fn))
        self.script.sort(key=lambda x: x[0])

    def step_minute(self) -> int:
        tw = self.twin
        while self.script and self.script[0][0] <= tw.t:
            self.script.pop(0)[1]()
        t, kw, pf = tw.step(1)
        if self.wiring is not None and hasattr(self.link, "channels"):
            self.link.channels(t, self.wiring.read(kw[0], pf[0]))
        else:
            self.link.energy(t, kw, pf)
        if tw.health:
            for raw in tw.health_packets(t, kw[0]):
                rssi, snr = tw.rf(struct.unpack_from("<H", raw, 1)[0])
                self.link.health(raw, rssi, snr)
        if (t + 1) % 60 == 0:
            self.link.production(t - 59, tw.take_hour_units())
        new = self.link.poll_alerts()
        if new:
            self.staff.on_alerts(new, t)
        self.staff.tick(t)
        return t

    def run_until(self, t_end: int) -> None:
        while self.twin.t < t_end:
            self.step_minute()


class LiveSim:
    """Runs a Runner in a background thread at an adjustable speed (sim-minutes per second)."""

    def __init__(self, runner: Runner, speed: float = 60.0, lock: threading.RLock | None = None):
        self.runner = runner
        self.speed = speed
        self.paused = False
        self.jump_to: int | None = None
        self.lock = lock or threading.RLock()
        self._stop = False
        self._thread: threading.Thread | None = None
        self.error: str | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="kaan-twin", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True

    def _loop(self) -> None:
        owed = 0.0
        last = time.perf_counter()
        try:
            while not self._stop:
                now = time.perf_counter()
                dt_real, last = now - last, now
                if self.jump_to is not None:
                    end = time.perf_counter() + 0.05
                    while self.runner.twin.t < self.jump_to and time.perf_counter() < end and not self._stop:
                        with self.lock:
                            self.runner.step_minute()
                    if self.runner.twin.t >= self.jump_to:
                        self.jump_to = None
                    owed = 0.0
                    time.sleep(0.001)             # let the web server threads in
                    continue
                if self.paused:
                    owed = 0.0
                    time.sleep(0.05)
                    continue
                owed = min(owed + self.speed * dt_real, self.speed * 0.5 + 1)
                n = int(owed)
                owed -= n
                for _ in range(n):
                    with self.lock:
                        self.runner.step_minute()
                time.sleep(0.02)
        except Exception as exc:                  # surface simulator crashes in the UI instead of dying silently
            import traceback
            self.error = f"{exc}\n{traceback.format_exc()}"

    def state(self) -> dict:
        tw = self.runner.twin
        return {"t": tw.t, "day": tw.t // DAY + 1, "speed": self.speed, "paused": self.paused,
                "jumping": self.jump_to is not None, "jump_to": self.jump_to, "adoption": self.runner.staff.adoption,
                "leak_ratio": tw.params.leak_ratio, "misaligned": sorted(tw.params.misaligned),
                "tank_start": tw.params.tank_start, "error": self.error}
