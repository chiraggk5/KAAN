"""The gateway's HTTP server: node ingest, the phone dashboard and its JSON API.

Ingest (what the hardware sends)
  POST /ingest/energy      {"node": "PN-A", "readings": [{"ch", "w", "var", "pf", "v", "a", optional time}, ...]}
                           raw panel-node inputs; the site file says which motor each input is
                           (the older {"asset_id", "kw", "pf"} form is still accepted)
  POST /ingest/health      {"packet": "<base64 or hex of the 45-byte packet>", optional "rssi", "snr"}   LoRa receiver
  POST /ingest/production  {"t" | "ts", "units"}                                        ERP / counter
      t = minutes since the site epoch; ts = Unix seconds; neither = stamped on receipt (age_s = seconds ago)

Dashboard API
  GET  /api/overview, /api/alerts, /api/ledger, /api/ledger.csv, /api/asset, /api/weekly, /api/integration
  POST /api/ack            {"id", "by"}        a person says "done"
  GET  /api/commission     install-day checks for every CT input and health node  (page: /setup)
  POST /api/commission/swap {"a", "b", "by"}   two motors' CTs are on each other's inputs: re-assign them
  POST /api/commission/ct   {"asset_id", "amps", "by"}
  POST /api/commission/signoff {"by", "company"}   the electrician's certificate  (page: /commission)

/sim/* exists only when a plant twin is attached. It is the demo's stand-in for
the factory and its people, and is not part of the product.
"""
from __future__ import annotations

import base64
import binascii
import datetime as dt
import json
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np

from ..site import DAY
from . import modbus, views
from .engine import Engine

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "web"))
RESULTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "sims", "results"))
IST = 19800


def _default(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    raise TypeError(type(o).__name__)


class EnergyAssembler:
    """Collects per-motor readings (any rate up to 1 s) into whole minutes for the engine."""

    def __init__(self, engine: Engine):
        self.eng = engine
        self.buf: dict[int, list] = {}
        self.lock = threading.Lock()

    def add(self, readings: list[dict], t_of) -> int:
        A = self.eng.A
        late: dict[tuple, list] = {}
        with self.lock:
            for r in readings:
                a = self.eng.idx.get(r.get("asset_id"))
                if a is None:
                    continue
                m = t_of(r)
                if m <= self.eng.t and m not in self.buf:          # that minute is already closed
                    late.setdefault((m, a), []).append(float(r.get("kw", 0.0)))
                    continue
                b = self.buf.get(m)
                if b is None:
                    b = self.buf[m] = [np.zeros(A), np.zeros(A), np.zeros(A)]
                b[0][a] += float(r.get("kw", 0.0))
                b[1][a] += float(r.get("pf", 0.0))
                b[2][a] += 1
            for (m, a), v in late.items():
                self.eng.book_late(m, a, sum(v) / len(v))
            if not self.buf:
                return 0
            newest = max(self.buf)
            done = sorted(m for m in self.buf if m < newest)       # a newer minute has started: these are complete
            for m in done:
                self._emit(m)
            return len(done)

    def _emit(self, m: int) -> None:
        kw, pf, n = self.buf.pop(m)
        n1 = np.maximum(n, 1)
        silent = n == 0                               # no reading from this motor's meter in this minute
        self.eng.ingest_energy_block(m, np.where(silent, np.nan, kw / n1)[None, :], np.where(silent, np.nan, pf / n1)[None, :])

    def flush(self) -> None:
        with self.lock:
            for m in sorted(self.buf):
                self._emit(m)


class GatewayServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, engine: Engine, host: str = "0.0.0.0", port: int = 8000, live=None, modbus_port: int | None = None,
                 opcua: dict | None = None, site_path: str | None = None):
        self.engine = engine
        self.site_path = site_path         # where install-day changes are saved; None = keep them in memory
        self.notifier = None               # kaan.gateway.notify.Notifier, when text messages are on
        self.clock = None                  # kaan.gateway.clock.ClockGuard on a real gateway; None in the demo
        self.live = live                   # kaan.twin.runner.LiveSim, or None on a real site
        self.modbus_port = modbus_port
        self.opcua = opcua or {"enabled": False}
        self.assembler = EnergyAssembler(engine)
        epoch = dt.datetime.fromisoformat(engine.site.epoch).replace(tzinfo=dt.timezone.utc).timestamp() - IST
        self.epoch_unix = epoch
        super().__init__((host, port), _Handler)

    def t_of(self, r: dict) -> int:
        """Site minute of a reading: explicit t, Unix ts, or "now" (minus age_s for buffered readings)."""
        if "t" in r:
            return int(r["t"])
        ts = float(r["ts"]) if "ts" in r else time.time() - float(r.get("age_s", 0.0))
        return int((ts - self.epoch_unix) // 60)

    def start(self) -> threading.Thread:
        th = threading.Thread(target=self.serve_forever, name="kaan-http", daemon=True)
        th.start()
        return th


class _Handler(BaseHTTPRequestHandler):
    server: GatewayServer
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):          # keep the console quiet
        return

    # ------------------------------------------------------------- plumbing
    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, default=_default, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        if n > 8_000_000:
            raise ValueError("body too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def _static(self, name: str) -> None:
        path = os.path.abspath(os.path.join(WEB, name))
        if not path.startswith(WEB + os.sep) or not os.path.isfile(path):
            self._json({"error": "not found"}, 404)
            return
        with open(path, "rb") as fh:
            data = fh.read()
        ctype = {".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".js": "application/javascript",
                 ".css": "text/css", ".html": "text/html"}.get(os.path.splitext(path)[1].lower())
        ctype = ctype or mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self._send(200, data, ctype)

    # ------------------------------------------------------------------ GET
    def do_GET(self) -> None:
        try:
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            eng, lang, p = self.server.engine, q.get("lang", "en"), u.path
            if p in ("/", "/index.html", "/app", "/app/"):
                return self._static("app/index.html")
            if p in ("/classic", "/classic/"):        # the first dashboard, kept for the Phase 2 screenshots
                return self._static("index.html")
            if p == "/api/overview":
                o = views.overview(eng, lang)
                o["sim"] = self.server.live.state() if self.server.live else None
                return self._json(o)
            if p == "/api/alerts":
                with eng.lock:
                    if q.get("raw"):
                        since = int(q.get("since", 0))
                        return self._json({"alerts": [a for a in eng.alerts if a["id"] > since]})
                    return self._json(views.alerts(eng, lang))
            if p == "/api/ledger":
                with eng.lock:
                    return self._json(views.ledger(eng))
            if p == "/api/ledger.csv":
                with eng.lock:
                    data = views.ledger_csv(eng).encode("utf-8")
                return self._send(200, data, "text/csv; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="kaan_mv_ledger.csv"'})
            if p == "/api/asset":
                with eng.lock:
                    if q.get("id") not in eng.idx:
                        return self._json({"error": "unknown asset"}, 404)
                    return self._json(views.asset_detail(eng, q["id"], lang))
            if p == "/api/weekly":
                with eng.lock:
                    wk = int(q.get("week") or max(1, (eng.t // DAY) // 7 + 1))
                    return self._json(views.weekly(eng, wk, lang))
            if p == "/api/integration":
                with eng.lock:
                    kit = views.kit(eng)
                    kit["late_booked"], kit["stale_minutes"] = eng.late_booked, eng.stale_minutes
                srv = self.server
                kit["clock"] = srv.clock.status(eng) if srv.clock else {"ok": True, "simulated": True,
                                                                        "message": "Simulated clock (demo)."}
                return self._json({"modbus": {"port": srv.modbus_port, "registers": modbus.describe(eng)},
                                   "opcua": srv.opcua, "kit": kit,
                                   "sms": srv.notifier.state() if srv.notifier else None})
            if p == "/api/mv_report":
                with eng.lock:
                    rep = views.mv_report(eng)
                rep["simulated"] = self.server.live is not None
                return self._json(rep)
            if p in ("/report", "/report.html"):
                return self._static("report.html")
            if p in ("/labels", "/labels.html"):
                from . import labels
                host = self.headers.get("Host", "")
                base = q.get("base") or (None if host.split(":")[0] in ("localhost", "127.0.0.1", "") else "http://" + host)
                return self._send(200, labels.page(eng.site, base).encode("utf-8"), "text/html; charset=utf-8")
            if p.startswith("/m/"):                   # a motor's QR label: straight to its page
                aid = p[3:].strip("/")
                if aid not in eng.idx:
                    return self._json({"error": "unknown motor"}, 404)
                return self._send(302, b"", "text/plain", {"Location": f"/#/motors/{aid}"})
            if p == "/api/summary":
                return self._json(views.summary(eng, lang))
            if p == "/api/floor":
                return self._json(views.floor(eng, lang))
            if p in ("/floor", "/floor.html"):
                return self._static("floor.html")
            if p in ("/setup", "/setup.html"):
                return self._static("setup.html")
            if p in ("/commission", "/commission.html"):
                return self._static("commission.html")
            if p == "/api/commission":
                with eng.lock:
                    rep = eng.comm.report(eng)
                rep["simulated"] = self.server.live is not None
                rep["site_saved"] = self.server.site_path is not None
                return self._json(rep)
            if p == "/api/sims":
                out = {}
                for name in ("sim_a", "sim_b"):
                    f = os.path.join(RESULTS, name + ".json")
                    if os.path.isfile(f):
                        with open(f, encoding="utf-8") as fh:
                            d = json.load(fh)
                        out[name] = d.get("summary", d)
                return self._json(out)
            if p == "/sim/state":
                return self._json(self.server.live.state() if self.server.live else {"attached": False})
            if p.startswith("/results/"):
                f = os.path.abspath(os.path.join(RESULTS, p[len("/results/"):]))
                if f.startswith(RESULTS + os.sep) and os.path.isfile(f):
                    with open(f, "rb") as fh:
                        return self._send(200, fh.read(), mimetypes.guess_type(f)[0] or "application/octet-stream")
                return self._json({"error": "not found"}, 404)
            return self._static(p.lstrip("/"))
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as exc:               # never take the gateway down because of one bad request
            self._json({"error": str(exc)}, 500)

    # ----------------------------------------------------------------- POST
    def do_POST(self) -> None:
        try:
            p = urlparse(self.path).path
            body = self._body()
            eng, srv = self.server.engine, self.server
            if p == "/ingest/energy":
                rows = body.get("readings", [])
                if body.get("node") is not None:            # raw inputs from a panel node: map them to motors
                    mapped = []
                    with eng.lock:
                        for r in rows:
                            t = srv.t_of(r)
                            aid = eng.comm.observe(body["node"], int(r["ch"]), t, float(r.get("w", 0.0)), r.get("var"),
                                                   float(r.get("pf", 0.0)), float(r.get("v", 0.0)), float(r.get("a", 0.0)))
                            if aid is not None:
                                kw, pf = eng.comm.to_motor(float(r.get("w", 0.0)), float(r.get("pf", 0.0)))
                                mapped.append({"asset_id": aid, "kw": kw, "pf": pf, "t": t})
                    rows = mapped
                n = srv.assembler.add(rows, srv.t_of)
                return self._json({"ok": True, "minutes_processed": n})
            if p == "/ingest/production":
                eng.ingest_production(srv.t_of(body), float(body["units"]), body.get("line", "L1"))
                return self._json({"ok": True})
            if p == "/ingest/health":
                raw = body.get("packet", "")
                try:
                    data = bytes.fromhex(raw) if len(raw) == 90 else base64.b64decode(raw, validate=True)
                except (ValueError, binascii.Error):
                    return self._json({"error": "packet must be base64 or hex"}, 400)
                try:
                    rssi, snr = body.get("rssi"), body.get("snr")
                    r = eng.ingest_health_packet(data, None if rssi is None else float(rssi), None if snr is None else float(snr))
                except ValueError as exc:
                    return self._json({"error": str(exc)}, 400)
                return self._json({"ok": True, "zone": r.get("zone") if r else None})
            if p == "/api/ack":
                try:
                    al = eng.ack_alert(int(body["id"]), str(body.get("by", "technician"))[:60])
                except KeyError as exc:
                    return self._json({"error": str(exc)}, 404)
                return self._json({"ok": True, "status": al["status"]})
            if p.startswith("/api/commission/"):
                return self._json(*self._commission(p, body))
            if p.startswith("/sim/"):
                if srv.live is None:
                    return self._json({"error": "no plant twin attached"}, 404)
                return self._json(self._sim(p, body))
            return self._json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as exc:
            self._json({"error": str(exc)}, 500)

    def _commission(self, p: str, body: dict) -> tuple[dict, int]:
        srv, eng = self.server, self.server.engine
        by = str(body.get("by") or "installer")[:60]
        with eng.lock:
            c, t = eng.comm, max(eng.t, 0)
            if p == "/api/commission/swap":
                a, b = body.get("a"), body.get("b")
                if a not in eng.idx or b not in eng.idx or a == b:
                    return {"error": "give two different motor ids"}, 400
                c.swap(a, b, by, t)
            elif p == "/api/commission/ct":
                amps = float(body.get("amps", 0))
                if body.get("asset_id") not in eng.idx or not 1 <= amps <= 2000:
                    return {"error": "give a motor id and the CT's rating in amps"}, 400
                c.set_ct(body["asset_id"], amps, by, t)
            elif p == "/api/commission/signoff":
                try:
                    return {"ok": True, "certificate": c.sign(eng, by, str(body.get("company") or "")[:80])}, 200
                except ValueError as exc:
                    return {"error": str(exc)}, 409
            else:
                return {"error": "not found"}, 404
            if srv.site_path:
                from ..site import save_site
                save_site(eng.site, srv.site_path)
        return {"ok": True, "saved": bool(srv.site_path)}, 200

    def _sim(self, p: str, body: dict) -> dict:
        live, eng = self.server.live, self.server.engine
        tw, staff = live.runner.twin, live.runner.staff
        if p == "/sim/speed":
            live.speed = float(min(max(body.get("speed", 60), 0), 720))
            live.paused = bool(body.get("paused", False))
        elif p == "/sim/jump":
            live.jump_to = max(tw.t, (int(body["day"]) - 1) * DAY + int(body.get("minute", 360)))
            live.paused = False
        elif p == "/sim/adoption":
            staff.adoption = float(min(max(body.get("adoption", 0), 0), 1))
        elif p == "/sim/act":
            with eng.lock:
                al = eng.alerts[int(body["alert_id"]) - 1]
                ok = staff.act_now(al, tw.t, by=str(body.get("by", "you (demo)"))[:60])
            return {"ok": ok, **live.state()}
        elif p == "/sim/inject":
            with eng.lock:
                kind, asset = body.get("kind"), body.get("asset_id")
                if asset not in tw.idx:
                    return {"ok": False, "error": "unknown asset"}
                if kind == "bearing":
                    ok = tw.inject_bearing_fault(asset, body.get("part", "outer"), float(body.get("start_g", 0.06)))
                    if not ok:
                        return {"ok": False, "error": "that motor has no health node"}
                elif kind == "drawing_more":
                    tw.set_extra_draw(asset, float(body.get("factor", 1.12)))
                elif kind == "leak":
                    tw.set_leak_ratio(float(body.get("ratio", 0.30)))
                elif kind in ("ct_reversed", "ct_wrong_phase", "ct_swap", "no_voltage"):
                    w = live.runner.wiring
                    if w is None:
                        return {"ok": False, "error": "this simulator has no panel wiring model"}
                    if kind == "ct_reversed":
                        w.reverse(asset)
                    elif kind == "ct_wrong_phase":
                        w.wrong_phase(asset)
                    elif kind == "no_voltage":
                        w.no_voltage.add(eng.site.assets[eng.idx[asset]].panel)
                    else:
                        other = body.get("other")
                        if other not in tw.idx or other == asset:
                            return {"ok": False, "error": "give a second motor to swap with"}
                        w.swap(asset, other)
                elif kind in ("node_loose", "node_far"):
                    nd = tw.node_for(asset)
                    if nd is None:
                        return {"ok": False, "error": "that motor has no health node"}
                    nd["loose" if kind == "node_loose" else "far"] = True
                else:
                    return {"ok": False, "error": "unknown fault kind"}
        elif p == "/sim/bump":
            with eng.lock:
                if body.get("asset_id") not in tw.idx:
                    return {"ok": False, "error": "unknown asset"}
                tw.bump(body["asset_id"], int(body.get("minutes", 3)))
        elif p == "/sim/fix_install":
            with eng.lock:
                if live.runner.wiring is not None:
                    live.runner.wiring.reset()
                for nd in tw.nodes:
                    nd["loose"] = nd["far"] = False
        else:
            return {"ok": False, "error": "unknown simulator command"}
        return {"ok": True, **live.state()}
