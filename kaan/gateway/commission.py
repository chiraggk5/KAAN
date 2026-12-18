"""Install day: is every CT on the right motor, the right way round, on the right phase?

The electrician who fits KAAN is usually not the person who will read its dashboard. They have one
visit, a panel full of look-alike cables, and no way to tell from a number on a screen whether a CT
is wrong. Each mistake below is common on a real install, and each silently corrupts the savings
ledger for months if nobody catches it on the day:

  reversed CT      clipped on with the arrow pointing to the supply: power reads negative
  wrong phase      CT on L2 while the voltage tap is on L1: the angle turns by 120 degrees
  swapped inputs   W1's cable on input 3 and W2's on input 2: right numbers, wrong motor
  wrong CT size    a 100 A CT on a 4 A motor (no resolution) or a 30 A CT on a 60 A motor (saturates)
  no voltage       the voltage-tap fuse not fitted: every power reading is zero
  loose sensor     health node held by a cable tie: it hears almost nothing

The panel node sends raw, signed readings per input (firmware/panel_node). This module keeps the
last few minutes of them, runs the checks, and produces the sign-off certificate.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import deque

from ..site import Site, panel_channels
from .. import packet

V_LL = 415.0
CT_SIZES = (5, 10, 20, 30, 50, 60, 100, 150, 200, 300, 400)
# A loosely held sensor (cable tie, magnet on paint) acts as a low-pass filter: the 2-6 kHz bearing band
# collapses first. Below both while the motor runs = not coupled to the machine.
LOOSE_HF, LOOSE_VEL = 0.008, 0.3    # g RMS in the high band, mm/s
KEEP = 15                      # readings kept per input (minutes, after the gateway averages them)


def full_load_amps(rated_kw: float, eff: float, pf: float) -> float:
    return rated_kw * 1000.0 / eff / (math.sqrt(3) * V_LL * max(pf, 0.3))


def suggest_ct(fla: float) -> int:
    for c in CT_SIZES:
        if c >= 1.25 * fla:
            return c
    return CT_SIZES[-1]


class Commissioning:
    def __init__(self, site: Site):
        self.site = site
        self.raw: dict[tuple[str, int], deque] = {}
        self.rf: dict[int, dict] = {}
        self.match: dict[int, deque] = {}    # node id -> did the last 12 captures agree with the meter?
        self.signoff: dict | None = None
        self.notes: list[dict] = []          # what the installer changed on the day
        self.remap()

    def remap(self) -> None:
        self.map = panel_channels(self.site)
        self.by_asset = {aid: key for key, aid in self.map.items()}

    # ------------------------------------------------------------------ input
    def observe(self, panel: str, ch: int, t: int, w: float, var: float | None, pf: float, v: float, a: float) -> str | None:
        """One averaged reading from one panel-node input. Returns the motor it belongs to, if any."""
        key = (str(panel), int(ch))
        d = self.raw.get(key)
        if d is None:
            d = self.raw[key] = deque(maxlen=KEEP)
        d.append((int(t), float(w), None if var is None else float(var), float(pf), float(v), float(a)))
        return self.map.get(key)

    def observe_match(self, node_id: int, agree: bool) -> None:
        """Did the node's 'motor running' flag agree with the panel meter at that minute?"""
        m = self.match.get(int(node_id))
        if m is None:
            m = self.match[int(node_id)] = deque(maxlen=12)
        m.append(bool(agree))

    def observe_rf(self, node_id: int, t: int, rssi: float | None, snr: float | None) -> None:
        r = self.rf.setdefault(int(node_id), {"n": 0, "rssi": None, "snr": None, "worst_rssi": None, "t": None})
        r["n"] += 1
        r["t"] = t
        if rssi is not None:
            r["rssi"] = float(rssi)
            r["worst_rssi"] = float(rssi) if r["worst_rssi"] is None else min(r["worst_rssi"], float(rssi))
        if snr is not None:
            r["snr"] = float(snr)

    @staticmethod
    def to_motor(w: float, pf: float, phases: float = 3.0) -> tuple[float, float]:
        """What the energy engine uses: motor kW (balanced load, one CT) and |PF|.

        A reversed CT still meters the right energy here, so nothing is lost while it waits to be
        turned round. A wrong-phase CT does not, which is why that one is flagged as a fault."""
        return abs(w) * phases / 1000.0, abs(pf)

    # ------------------------------------------------------------------ checks
    def _latest(self, key, now: int, n: int = 3):
        d = self.raw.get(key)
        if not d:
            return None
        rows = [r for r in list(d)[-n:] if now - r[0] <= 5]
        if not rows:
            return {"stale": True, "age": now - d[-1][0]}
        k = len(rows)
        w = sum(r[1] for r in rows) / k
        qs = [r[2] for r in rows if r[2] is not None]
        return {"stale": False, "age": now - rows[-1][0], "w": w, "var": sum(qs) / len(qs) if qs else None,
                "pf": sum(r[3] for r in rows) / k, "v": sum(r[4] for r in rows) / k, "a": sum(r[5] for r in rows) / k}

    def check_input(self, key, now: int) -> dict:
        aid = self.map.get(key)
        x = self.site.assets[self.site.asset_index()[aid]] if aid else None
        out = {"panel": key[0], "ch": key[1], "asset_id": aid, "name": x.name if x else None,
               "location": x.location if x else "", "findings": [], "status": "unused" if x is None else "waiting"}
        r = self._latest(key, now)
        if r is not None and not r["stale"]:
            out.update({k: round(r[k], 3) if r[k] is not None else None for k in ("w", "var", "pf", "v", "a")})
        if x is None:
            if r and not r["stale"] and r["a"] > 1.0:
                out["status"] = "warn"
                out["findings"].append({"code": "unmapped_current", "text": f"{r['a']:.1f} A on an input the site file says is empty.",
                                        "fix": "A CT is fitted here but no motor is assigned. Assign it, or move the CT to the right input."})
            return out
        fla = full_load_amps(x.rated_kw, x.eff, x.pf_loaded)
        out["fla"] = round(fla, 1)
        out["ct_amps"] = x.ct_amps
        F = out["findings"]

        def find(status, code, text, fix):
            F.append({"code": code, "status": status, "text": text, "fix": fix})

        # CT sizing is known before anything runs
        if fla > 1.05 * x.ct_amps:
            find("fail", "ct_too_small", f"A {x.ct_amps:.0f} A CT on a motor that draws about {fla:.0f} A at full load.",
                 f"It will saturate and read low. Fit a {suggest_ct(fla)} A CT and set its size on this page.")
        elif fla < 0.1 * x.ct_amps:
            find("warn", "ct_too_big", f"A {x.ct_amps:.0f} A CT on a motor that draws about {fla:.1f} A at full load.",
                 f"Readings below a tenth of a CT's rating lose accuracy. A {suggest_ct(fla)} A CT is a better fit.")
        if r is None:
            find("waiting", "no_data", "No reading from this input yet.",
                 f"Check that panel node {key[0]} is powered and on the gateway's Wi-Fi. Its label must say {key[0]}.")
        elif r["stale"]:
            find("fail", "silent", f"This input stopped reporting {r['age']} min ago.",
                 f"Panel node {key[0]} has gone quiet: check its supply and Wi-Fi.")
        else:
            v, a, w, q, pf = r["v"], r["a"], r["w"], r["var"], r["pf"]
            if v < 50:
                find("fail", "no_voltage", f"Voltage reads {v:.0f} V.",
                     "No voltage reference: fit or replace the fuse on the voltage tap, then check the tap lead.")
            elif v > 360:
                find("fail", "voltage_ll", f"Voltage reads {v:.0f} V: that is phase-to-phase.",
                     "The tap must go from one phase to neutral (about 230 V). Move the second lead to neutral.")
            elif not 200 <= v <= 260:
                find("warn", "voltage_odd", f"Voltage reads {v:.0f} V, outside 200 to 260 V.",
                     "Check the tap is on a phase and neutral, and the voltage calibration.")
            running = a >= max(1.0, 0.12 * fla)
            if not running:
                find("waiting", "motor_off", f"The motor looks off ({a:.1f} A).",
                     "Switch it on, loaded if possible, to finish the direction and phase checks.")
            elif v >= 50:
                # angle of the measured power: a healthy induction motor sits between 0 and about 85 degrees
                ang = math.degrees(math.atan2(q, w)) % 360 if q is not None else (0.0 if w >= 0 else 200.0)
                out["angle"] = round(ang, 0)
                if 180 < ang <= 285:
                    find("fail", "reversed", "Power reads negative: this CT is on backwards.",
                         "Unclip it, turn it round so the arrow on the CT points towards the motor, and clip it back. "
                         "KAAN still counts this motor's energy correctly in the meantime.")
                elif 95 < ang <= 180 or 285 < ang <= 345:
                    find("fail", "wrong_phase", f"The current is {ang:.0f} degrees from the voltage. A motor sits between 0 and 85.",
                         "This CT is on a different phase from the voltage tap. Move it to the phase the tap is on "
                         "(the same cable colour). Its energy readings are wrong until then.")
                elif 85 < ang <= 95:
                    find("warn", "angle_odd", "The power factor is close to zero.",
                         "Normal for a motor running empty. Load it and look again; if it stays, check the CT phase.")
                kw = abs(w) * 3 / 1000.0
                rated_in = x.rated_kw / x.eff
                if kw > 1.3 * rated_in and not any(f["code"] in ("wrong_phase",) for f in F):
                    find("fail", "too_much", f"Reads {kw:.1f} kW on a {x.rated_kw:g} kW motor.",
                         "Either this input is wired to a bigger motor (see the switch test below), or the CT size set here "
                         "is not the CT that is fitted.")
                if a > 1.1 * x.ct_amps:
                    find("fail", "ct_saturating", f"{a:.0f} A through a {x.ct_amps:.0f} A CT.", f"Fit a {suggest_ct(a)} A CT.")
        worst = "ok"
        for f in F:
            if f["status"] == "fail":
                worst = "fail"
            elif f["status"] == "warn" and worst != "fail":
                worst = "warn"
            elif f["status"] == "waiting" and worst == "ok":
                worst = "waiting"
        out["status"] = worst
        return out

    def check_node(self, eng, nid: int, a: int, now: int) -> dict:
        x = eng.site.assets[a]
        h = eng.health[a]
        rf = self.rf.get(nid, {})
        F = []

        def find(status, code, text, fix):
            F.append({"code": code, "status": status, "text": text, "fix": fix})

        last = h.last
        out = {"node_id": nid, "asset_id": x.id, "name": x.name, "location": x.location, "packets": len(h.hist),
               "heard": rf.get("n", 0), "rssi": rf.get("rssi"), "snr": rf.get("snr"),
               "battery_v": None if h.battery_mv is None else round(h.battery_mv / 1000.0, 2),
               "age_min": None if h.last_seen is None else now - h.last_seen}
        if h.last_seen is None:
            find("waiting", "never", "Not heard yet.",
                 f"Wake it with the magnet or the reset button, within sight of the receiver. Its label must say {nid}.")
        else:
            if now - h.last_seen > 7 * 60:
                find("fail", "silent", f"Last heard {now - h.last_seen} min ago.", "Check its battery and that it is in range.")
            if rf.get("rssi") is not None and (rf["rssi"] < -115 or (rf.get("snr") is not None and rf["snr"] < -7)):
                find("warn", "weak", f"Weak radio link: {rf['rssi']:.0f} dBm, SNR {rf.get('snr', 0):.0f} dB.",
                     "Packets will be lost in a busy shop. Move the receiver higher, or fit the receiver's external antenna "
                     "outside any steel panel.")
            if h.battery_mv is not None and h.battery_mv < 3300:
                find("warn", "battery", f"Battery at {h.battery_mv / 1000:.2f} V.", "Fit a fresh cell before leaving site.")
            if last is not None:
                if last.get("flags", 0) & packet.FLAG_SENSOR_FAULT:
                    find("fail", "sensor_fault", "The node reports a sensor fault.", "Re-seat the sensor board; replace the node if it persists.")
                if now - last["t_min"] <= 180 and last["hf_rms"] < LOOSE_HF and last["vel_rms"] < LOOSE_VEL:
                    find("fail", "loose", f"It hears almost nothing ({last['vel_rms']:.2f} mm/s) while the motor runs.",
                         "It is not fixed firmly. Use the M6 stud in the tapped hole, or the epoxy pad on bare metal. "
                         "A cable tie, or a magnet on paint, filters out the bearing signal.")
            m = self.match.get(nid)
            bad = 0 if not m else sum(1 for x in m if not x)
            if bad >= 3 and bad > 0.3 * len(m):
                find("warn", "mismatch", f"In {bad} of the last {len(m)} captures the node and the meter disagreed on whether the motor runs.",
                     f"This node may be on a different motor. Check its label says {x.id} ({x.name}) and that it sits on the "
                     "motor body, not the frame or a guard.")
        worst = "ok"
        for f in F:
            worst = {"fail": "fail", "warn": "warn" if worst != "fail" else worst,
                     "waiting": worst if worst in ("fail", "warn") else "waiting"}[f["status"]]
        out["status"], out["findings"] = worst, F
        return out

    def switches(self, now: int, window: int = 6) -> list[dict]:
        """Every input that switched on or off in the last few minutes, newest first: the electrician's
        switch test. In a running plant other motors switch too (a trim compressor cutting in), so the
        page shows them all and lets the electrician say which one they caused."""
        out = []
        for key, d in self.raw.items():
            rows = [r for r in d if now - r[0] <= window]
            for i in range(1, len(rows)):
                a0, a1 = rows[i - 1][5], rows[i][5]
                if abs(a1 - a0) < 1.0 or min(a0, a1) > 0.3 * max(a0, a1):     # a switch, not a load swing
                    continue
                out.append({"panel": key[0], "ch": key[1], "asset_id": self.map.get(key), "from_a": round(a0, 1),
                            "to_a": round(a1, 1), "t": rows[i][0], "went": "on" if a1 > a0 else "off"})
        out.sort(key=lambda s: -s["t"])
        return out[:6]

    def report(self, eng) -> dict:
        now = max(eng.t, 0)
        s = self.site
        panels = []
        for pn in sorted({x.panel for x in s.assets} | {k[0] for k in self.raw}):
            used = {k[1] for k in self.map if k[0] == pn}
            seen = {k[1] for k in self.raw if k[0] == pn}
            inputs = [self.check_input((pn, ch), now) for ch in range(6) if ch in used or ch in seen]
            ages = [now - self.raw[(pn, ch)][-1][0] for ch in seen]
            panels.append({"panel": pn, "inputs": inputs, "age_min": min(ages) if ages else None})
        nodes = [self.check_node(eng, nid, a, now) for nid, a in sorted(eng.node_map.items())]
        items = [i for p in panels for i in p["inputs"] if i["status"] != "unused"] + nodes
        tally = {k: sum(1 for i in items if i["status"] == k) for k in ("ok", "warn", "fail", "waiting")}
        sws = self.switches(now)
        for sw in sws:
            sw["when"] = s.label(sw["t"])
            if sw["asset_id"]:
                sw["name"] = s.assets[s.asset_index()[sw["asset_id"]]].name
        sw = sws[0] if sws else None
        return {"now": s.label(now), "t": now, "panels": panels, "nodes": nodes, "tally": tally,
                "ready": tally["fail"] == 0, "last_switch": sw, "switches": sws, "signoff": self.signoff, "notes": self.notes,
                "motors": [{"id": x.id, "name": x.name, "panel": x.panel, "ch": self.by_asset.get(x.id, (None, None))[1]} for x in s.assets]}

    # ------------------------------------------------------------------ changes on the day
    def swap(self, asset_a: str, asset_b: str, by: str, t: int) -> None:
        """Two motors' CTs are on each other's inputs: fix it in the site file, not in the panel."""
        idx = self.site.asset_index()
        xa, xb = self.site.assets[idx[asset_a]], self.site.assets[idx[asset_b]]
        ka, kb = self.by_asset[asset_a], self.by_asset[asset_b]
        for x in self.site.assets:                       # pin every motor's input so the swap cannot ripple
            x.channel = self.by_asset[x.id][1]
        xa.panel, xa.channel, xb.panel, xb.channel = kb[0], kb[1], ka[0], ka[1]
        self.remap()
        self.notes.append({"t": t, "when": self.site.label(t), "by": by,
                           "what": f"{asset_a} and {asset_b} swapped: {asset_a} is {kb[0]} input {kb[1]}, {asset_b} is {ka[0]} input {ka[1]}"})

    def set_ct(self, asset_id: str, amps: float, by: str, t: int) -> None:
        x = self.site.assets[self.site.asset_index()[asset_id]]
        old, x.ct_amps = x.ct_amps, float(amps)
        self.notes.append({"t": t, "when": self.site.label(t), "by": by, "what": f"{asset_id} CT size {old:g} A -> {amps:g} A"})

    def sign(self, eng, by: str, company: str) -> dict:
        rep = self.report(eng)
        if not rep["ready"]:
            raise ValueError("fix the items marked red before signing off")
        body = {"site": self.site.name, "cluster": self.site.cluster, "signed_by": by, "company": company,
                "when": rep["now"], "t": rep["t"], "tally": rep["tally"], "notes": self.notes,
                "inputs": [{k: i.get(k) for k in ("panel", "ch", "asset_id", "status", "v", "a", "pf", "angle", "ct_amps")}
                           | {"findings": [f["code"] for f in i["findings"]]}
                           for p in rep["panels"] for i in p["inputs"] if i["status"] != "unused"],
                "nodes": [{k: n.get(k) for k in ("node_id", "asset_id", "status", "rssi", "snr", "battery_v", "packets")}
                          | {"findings": [f["code"] for f in n["findings"]]} for n in rep["nodes"]]}
        body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
        self.signoff = body
        return body
