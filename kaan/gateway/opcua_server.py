"""Optional OPC UA server: the same read-only values as the Modbus map, with names.

Needs the `asyncua` package (pip install asyncua). The gateway runs without it;
start it with  python run_demo.py --opcua.

Address space (namespace urn:kaan:gateway)
  Objects / KAAN / Site    PowerKw, EnergyTodayKwh, EnergyPerUnitIndex, VerifiedKwhSaved,
                           VerifiedKgCo2, OpenAlerts, SiteDay, Mode
  Objects / KAAN / Motors / <id>
                           Name, State, PowerKw, PowerFactor, EnergyKwh, NonProductiveKwh,
                           VerifiedKwhSaved, HealthIndex, AnomalyScore, VelocityRms, IsoZone,
                           BearingTemperatureC, OpenAlerts
Nothing is writable: KAAN never controls a motor.
"""
from __future__ import annotations

import asyncio
import threading

from ..site import DAY, MODE_NAMES

NAMESPACE = "urn:kaan:gateway"


def available() -> bool:
    try:
        import asyncua  # noqa: F401
        return True
    except ImportError:
        return False


def snapshot(eng) -> dict:
    with eng.lock:
        t = max(eng.t, 0)
        tot = eng.ledger.totals()
        if eng.baseline is None:
            idx = 100.0
        else:
            actual = sum(float(g.kwh.sum()) for d, g in eng.days.items() if d >= eng.site.baseline_days)
            idx = 100.0 * (1 - tot["kwh"] / (actual + tot["kwh"])) if actual + tot["kwh"] > 0 else 100.0
        open_by: dict[int, int] = {}
        for al in eng.alerts:
            if al["status"] == "open":
                open_by[al["asset"]] = open_by.get(al["asset"], 0) + 1
        site = {"PowerKw": float(eng.kw.sum()), "EnergyTodayKwh": float(eng.cur.kwh.sum()) if eng.cur else 0.0,
                "EnergyPerUnitIndex": float(idx), "VerifiedKwhSaved": float(tot["kwh"]),
                "VerifiedKgCo2": float(tot["t_co2"] * 1000.0), "OpenAlerts": int(sum(open_by.values())),
                "SiteDay": int(t // DAY + 1), "Mode": MODE_NAMES[eng.site.mode(t)]}
        motors = {}
        for a, x in enumerate(eng.site.assets):
            h = eng.health.get(a)
            last = h.last if h else None
            motors[x.id] = {
                "Name": x.name, "State": "off" if not eng.on[a] else ("idle" if eng.nonprod[a] else "running"),
                "PowerKw": float(eng.kw[a]), "PowerFactor": float(eng.pf[a]), "EnergyKwh": float(eng.kwh_total[a]),
                "NonProductiveKwh": float(eng.waste_total[a]),
                "VerifiedKwhSaved": float(eng.ledger.by_asset.get(x.id, 0.0)),
                "HealthIndex": float(h.health) if h and h.health is not None else -1.0,
                "AnomalyScore": float(eng.anomaly_score(a)),
                "VelocityRms": float(last["vel_rms"]) if last else -1.0,
                "IsoZone": (h.zone or "") if h else "",
                "BearingTemperatureC": float(last["temp_c"]) if last else -1.0,
                "OpenAlerts": int(open_by.get(a, 0))}
        return {"site": site, "motors": motors}


class OpcUaServer:
    def __init__(self, engine, port: int = 4840, period: float = 1.0):
        self.engine = engine
        self.port = port
        self.period = period
        self.endpoint = f"opc.tcp://0.0.0.0:{port}/kaan/"
        self.ready = threading.Event()
        self.error: str | None = None
        self._stop = False

    def start(self) -> threading.Thread:
        th = threading.Thread(target=lambda: asyncio.run(self._run()), name="kaan-opcua", daemon=True)
        th.start()
        return th

    def stop(self) -> None:
        self._stop = True

    async def _run(self) -> None:
        try:
            from asyncua import Server
            server = Server()
            await server.init()
            server.set_endpoint(self.endpoint)
            server.set_server_name("KAAN site gateway")
            ns = await server.register_namespace(NAMESPACE)
            root = await server.nodes.objects.add_object(ns, "KAAN")
            snap = snapshot(self.engine)
            site_obj = await root.add_object(ns, "Site")
            nodes: dict[tuple, object] = {}
            for k, v in snap["site"].items():
                nodes[("site", k)] = await site_obj.add_variable(ns, k, v)
            motors = await root.add_folder(ns, "Motors")
            for mid, vals in snap["motors"].items():
                obj = await motors.add_object(ns, mid)
                for k, v in vals.items():
                    nodes[(mid, k)] = await obj.add_variable(ns, k, v)
            async with server:
                self.ready.set()
                while not self._stop:
                    await asyncio.sleep(self.period)
                    snap = snapshot(self.engine)
                    for k, v in snap["site"].items():
                        await nodes[("site", k)].write_value(v)
                    for mid, vals in snap["motors"].items():
                        for k, v in vals.items():
                            await nodes[(mid, k)].write_value(v)
        except Exception as exc:                      # never take the gateway down with it
            self.error = f"{type(exc).__name__}: {exc}"
            self.ready.set()
