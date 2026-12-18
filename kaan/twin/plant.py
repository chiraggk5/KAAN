"""A 15-motor plant twin: the factory KAAN is bolted onto.

It stands in for the hardware and the people until the bench rig and the field
week exist. It produces exactly what the real nodes would send - one kW / PF
reading per motor per minute, hourly production counts, and health-node feature
packets - so the gateway code is the same code that will run on site.

Habits (assumptions, from the design deck)
  * non-essential motors are left on in 70 % of breaks
  * after-shift overruns happen on 35 % of days (each process motor joins with
    probability 0.7 and runs on for a log-normal time, median 50 min)
  * utilities are left on overnight on 20 % of nights
  * air leaks are 30 % of process air demand
  * one blower is misaligned and draws 3.5 % more

Every random draw for a day comes from a generator seeded by (seed, day), and
never depends on what KAAN or the staff do. So a counterfactual - the same
factory, same draws, no KAAN - is available minute by minute, and the true
saving is known exactly.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from scipy.signal import lfilter

from .. import dsp, packet, signals
from ..bearing import orders_for
from ..site import BREAK, DAY, PROD, SHUT, WEEK, Site

DAY_START = 360          # a "plant day" runs 06:00 -> 06:00 so a night belongs to the day before it
CAPTURE_N = 53760        # 2.016 s at 26,667 Hz - an FFT-friendly length


@dataclass
class Habits:
    p_break_left_on: float = 0.70
    p_overrun_day: float = 0.35
    p_overrun_motor: float = 0.70
    overrun_median_min: float = 50.0
    overrun_sigma: float = 0.60
    p_overnight_cooling: float = 0.20
    p_overnight_compressor: float = 0.20
    leak_ratio: float = 0.30          # leak flow / process air demand
    air_demand: float = 0.65          # process air at nominal throughput, fraction of C1 capacity
    break_air: float = 0.05           # residual air use in breaks, fraction of process demand
    air_noise_sd: float = 0.15
    c2_capacity: float = 0.60         # C2 capacity relative to C1
    unload_frac: float = 0.30         # unloaded compressor draw, fraction of full load
    tank_start: int = 19 * 60         # tank pump start, minute of day (inside the 18-22 h peak)
    tank_minutes: int = 120
    misaligned: tuple = ("B1",)
    misalign_extra: float = 0.035
    units_per_min: float = 2.0
    day_sd: float = 0.05              # day-to-day throughput variation
    week_sd: float = 0.06             # week-to-week order-book variation
    drift_sd: float = 0.01            # day-to-day drift in each motor's draw (ambient, material)
    meter_sd: float = 0.004           # panel-node measurement noise


@dataclass
class Params:
    """The things KAAN-prompted actions can change."""
    leak_ratio: float
    misaligned: frozenset
    tank_start: int


class PlantTwin:
    def __init__(self, site: Site, seed: int = 1, habits: Habits | None = None, health: bool = True,
                 capture_every: int = 60, scale: float = 1.0):
        self.site = site
        self.seed = int(seed)
        self.hb = habits or Habits()
        self.A = len(site.assets)
        self.idx = site.asset_index()
        self.t = 0
        self.scale = scale
        a = site.assets
        self.role = [x.role for x in a]
        self.rated_in = np.array([x.rated_kw / x.eff for x in a]) * scale
        self.load = np.array([x.load_frac for x in a])
        self.idle = np.array([x.idle_frac for x in a])
        self.fixed = np.array([x.fixed_share for x in a])
        self.pf_l = np.array([x.pf_loaded for x in a])
        self.is_proc = np.array([r == "process" for r in self.role])
        self.is_util = np.array([r == "utility" for r in self.role])
        self.comp = [i for i, r in enumerate(self.role) if r == "compressor"]
        self.flex = [i for i, r in enumerate(self.role) if r == "flexible"]
        self.base = Params(self.hb.leak_ratio, frozenset(self.hb.misaligned), self.hb.tank_start)
        self.params = replace(self.base)
        self.off_until = np.zeros(self.A, dtype=np.int64)
        self.extra_draw = np.ones(self.A)           # demo: a motor quietly drawing more
        rng = np.random.default_rng([self.seed, 3])
        nw = 80
        wk = np.ones(nw)
        e = rng.standard_normal(nw) * self.hb.week_sd
        for i in range(1, nw):
            wk[i] = 1.0 + 0.5 * (wk[i - 1] - 1.0) + e[i]
        dn = rng.standard_normal(nw * 7) * self.hb.day_sd
        self.day_factor = np.clip(np.repeat(wk, 7) * (1.0 + dn), 0.7, 1.3)
        self._cache: dict = {}
        # running totals by calendar day
        self.kwh_by_day: dict[int, float] = {}
        self.cf_by_day: dict[int, float] = {}
        self.units_by_day: dict[int, float] = {}
        self.nonprod_cf_by_day: dict[int, float] = {}
        self.comp_cf_by_day: dict[int, float] = {}
        self._hour_units = 0.0
        # health nodes
        self.health = health
        self.capture_every = capture_every
        self.nodes: list[dict] = []
        if health:
            n = 0
            for i, x in enumerate(a):
                if x.critical:
                    r = np.random.default_rng([self.seed, 5, i])
                    self.nodes.append({
                        "node_id": 101 + n, "asset": i, "seq": 0, "battery_mv": 3600.0, "offset": 7 * n + 3,
                        "v1x": float(r.uniform(0.55, 0.85)), "v2x": float(r.uniform(0.2, 0.35)),
                        "noise": float(r.uniform(0.022, 0.03)), "res_hz": float(r.uniform(2400, 4200)),
                        "bearing_amp": 0.0, "bearing_t0": None, "bearing_kind": "outer", "last_tx": -10 ** 9,
                        "rssi": float(r.uniform(-104, -82)), "snr": float(r.uniform(4, 9)), "loose": False, "far": False,
                        "cfg": dsp.NodeConfig(shaft_hz=x.rpm / 60.0, orders=orders_for(x.bearing))})
                    n += 1
        self.rng_live = np.random.default_rng([self.seed, 11])

    # ------------------------------------------------------------------ plan
    def _draws(self, d: int) -> dict:
        hb, A = self.hb, self.A
        rng = np.random.default_rng([self.seed, 7, d + 10])
        nb = max(len(self.site.breaks), 1)
        dr = {
            "drift": 1.0 + hb.drift_sd * rng.standard_normal(A),
            "break_u": rng.random((nb, A)),
            "overrun_day": rng.random(), "overrun_u": rng.random(A),
            "overrun_dur": hb.overrun_median_min * np.exp(hb.overrun_sigma * rng.standard_normal(A)),
            "cool_u": rng.random(), "comp_u": rng.random(),
            "meter": 1.0 + hb.meter_sd * rng.standard_normal((DAY, A)),
        }
        phi = 0.9
        dr["air"] = lfilter([np.sqrt(1 - phi * phi)], [1.0, -phi], rng.standard_normal(DAY)) * hb.air_noise_sd
        return dr

    def _plan(self, d: int, p: Params):
        """kW, PF, non-productive flag for every minute of plant day d, and units per minute."""
        hb, A, site = self.hb, self.A, self.site
        kw = np.zeros((DAY, A))
        pf = np.zeros((DAY, A))
        npd = np.zeros((DAY, A), dtype=bool)
        units = np.zeros(DAY)
        if d < 0:
            return kw, pf, npd, units
        dr = self._draws(d)
        tabs = DAY_START + d * DAY + np.arange(DAY)
        mode = site.week_mode[tabs % WEEK]
        prod, brk = mode == PROD, mode == BREAK
        active = np.flatnonzero(mode != SHUT)
        work = active.size > 0 and int(mode[0]) != SHUT       # a working plant day starts in production
        f_d = float(self.day_factor[d % self.day_factor.size])
        mis = np.array([1.0 + (hb.misalign_extra if x.id in p.misaligned else 0.0) for x in site.assets])
        loaded = self.rated_in * self.load * (self.fixed + (1 - self.fixed) * f_d) * dr["drift"] * mis
        idle = self.rated_in * self.load * self.idle * dr["drift"] * mis
        if work:
            last = int(active[-1])
            day_part = np.arange(DAY) <= last
            night = ~day_part
            # --- process motors
            pr = self.is_proc
            kw[np.ix_(prod, pr)] = loaded[pr]
            pf[np.ix_(prod, pr)] = self.pf_l[pr]
            bid = np.cumsum(np.diff(np.concatenate([[0], brk.astype(int)])) == 1) - 1     # break number per minute
            for b in range(int(bid.max()) + 1 if brk.any() else 0):
                rows = brk & (bid == b)
                left = pr & (dr["break_u"][b % dr["break_u"].shape[0]] < hb.p_break_left_on)
                kw[np.ix_(rows, left)] = idle[left]
                pf[np.ix_(rows, left)] = 0.45
                npd[np.ix_(rows, left)] = True
            if dr["overrun_day"] < hb.p_overrun_day:
                for a in np.flatnonzero(pr & (dr["overrun_u"] < hb.p_overrun_motor)):
                    n = int(min(max(round(dr["overrun_dur"][a]), 3), DAY - last - 1))
                    kw[last + 1:last + 1 + n, a] = idle[a]
                    pf[last + 1:last + 1 + n, a] = 0.45
                    npd[last + 1:last + 1 + n, a] = True
            # --- utilities: run through breaks; sometimes left on all night
            ut = self.is_util
            kw[np.ix_(day_part, ut)] = loaded[ut]
            pf[np.ix_(day_part, ut)] = self.pf_l[ut]
            if dr["cool_u"] < hb.p_overnight_cooling:
                kw[np.ix_(night, ut)] = loaded[ut]
                pf[np.ix_(night, ut)] = self.pf_l[ut]
                npd[np.ix_(night, ut)] = True
            # --- compressed air: lead compressor C1, trim compressor C2
            if self.comp:
                c1 = self.comp[0]
                demand = np.where(prod, hb.air_demand * f_d * np.clip(1.0 + dr["air"], 0.3, 1.7), 0.0)
                demand = np.where(brk, hb.air_demand * hb.break_air * f_d, demand)
                comp_night = dr["comp_u"] < hb.p_overnight_compressor
                press = day_part | (night & comp_night)
                q = np.where(press, demand + p.leak_ratio * hb.air_demand, 0.0)
                duty1 = np.clip(q, 0, 1)
                kw[:, c1] = np.where(press, self.rated_in[c1] * dr["drift"][c1] * (hb.unload_frac + (1 - hb.unload_frac) * duty1), 0.0)
                pf[:, c1] = np.where(press, 0.50 + 0.36 * duty1, 0.0)
                npd[:, c1] = night & comp_night
                if len(self.comp) > 1:
                    c2 = self.comp[1]
                    need = day_part & (q > 1.0)
                    duty2 = np.clip((q - 1.0) / hb.c2_capacity, 0, 1)
                    kw[:, c2] = np.where(need, self.rated_in[c2] * dr["drift"][c2] * (hb.unload_frac + (1 - hb.unload_frac) * duty2), 0.0)
                    pf[:, c2] = np.where(need, 0.50 + 0.36 * duty2, 0.0)
            # --- flexible load: the overhead tank pump
            for a in self.flex:
                i0 = (p.tank_start - DAY_START) % DAY
                kw[i0:i0 + hb.tank_minutes, a] = loaded[a]
                pf[i0:i0 + hb.tank_minutes, a] = self.pf_l[a]
            units = np.where(prod, hb.units_per_min * f_d, 0.0)
        kw *= dr["meter"]
        return kw, pf, npd, units

    def _get(self, d: int):
        key = (d, self.params.leak_ratio, self.params.misaligned, self.params.tank_start)
        c = self._cache.get("cur")
        if c is None or c[0] != key:
            c = (key, self._plan(d, self.params))
            self._cache["cur"] = c
        b = self._cache.get("base")
        if b is None or b[0] != d:
            same = self.params == self.base
            b = (d, c[1] if same else self._plan(d, self.base))
            self._cache["base"] = b
        return c[1], b[1]

    # ------------------------------------------------------------------ step
    def step(self, n: int = 1):
        """Advance n minutes. Returns (t0, kw[n, A], pf[n, A])."""
        A = self.A
        kw_out = np.zeros((n, A))
        pf_out = np.zeros((n, A))
        t0 = self.t
        for k in range(n):
            t = self.t
            d, i = divmod(t - DAY_START, DAY)
            (kw, pf, _npd, units), (kw_b, _pf_b, npd_b, _u_b) = self._get(d)
            row = kw[i] * self.extra_draw
            prow = pf[i]
            off = t < self.off_until
            if off.any():
                row = np.where(off, 0.0, row)
                prow = np.where(off, 0.0, prow)
            kw_out[k], pf_out[k] = row, prow
            cd = t // DAY
            self.kwh_by_day[cd] = self.kwh_by_day.get(cd, 0.0) + float(row.sum()) / 60.0
            self.cf_by_day[cd] = self.cf_by_day.get(cd, 0.0) + float(kw_b[i].sum()) / 60.0
            self.nonprod_cf_by_day[cd] = self.nonprod_cf_by_day.get(cd, 0.0) + float((kw_b[i] * npd_b[i]).sum()) / 60.0
            if self.comp:
                self.comp_cf_by_day[cd] = self.comp_cf_by_day.get(cd, 0.0) + float(kw_b[i, self.comp].sum()) / 60.0
            self.units_by_day[cd] = self.units_by_day.get(cd, 0.0) + float(units[i])
            self._hour_units += float(units[i])
            self._last_row = row
            self.t += 1
        return t0, kw_out, pf_out

    def take_hour_units(self) -> float:
        u, self._hour_units = self._hour_units, 0.0
        return u

    def is_on(self, asset_id: str) -> bool:
        return bool(getattr(self, "_last_row", np.zeros(self.A))[self.idx[asset_id]] > 0)

    # --------------------------------------------------------- things people do
    def switch_off(self, asset_id: str) -> None:
        """Someone walks over and switches the motor off until it is next needed."""
        self.off_until[self.idx[asset_id]] = self.site.next_production(self.t)

    def set_leak_ratio(self, ratio: float) -> None:
        self.params = replace(self.params, leak_ratio=float(ratio))

    def fix_alignment(self, asset_id: str) -> None:
        self.params = replace(self.params, misaligned=self.params.misaligned - {asset_id})

    def set_tank_start(self, minute_of_day: int) -> None:
        self.params = replace(self.params, tank_start=int(minute_of_day))

    def inject_bearing_fault(self, asset_id: str, kind: str = "outer", start_g: float = 0.03) -> bool:
        for nd in self.nodes:
            if self.site.assets[nd["asset"]].id == asset_id:
                nd["bearing_amp"], nd["bearing_t0"], nd["bearing_kind"] = start_g, self.t, kind
                return True
        return False

    def replace_bearing(self, asset_id: str) -> None:
        for nd in self.nodes:
            if self.site.assets[nd["asset"]].id == asset_id:
                nd["bearing_amp"], nd["bearing_t0"] = 0.0, None

    def set_extra_draw(self, asset_id: str, factor: float) -> None:
        self.extra_draw[self.idx[asset_id]] = factor

    def bump(self, asset_id: str, minutes: int = 3) -> None:
        """The electrician's switch test: stop one motor for a few minutes."""
        self.off_until[self.idx[asset_id]] = max(self.off_until[self.idx[asset_id]], self.t + minutes)

    def node_for(self, asset_id: str) -> dict | None:
        for nd in self.nodes:
            if self.site.assets[nd["asset"]].id == asset_id:
                return nd
        return None

    def rf(self, node_id: int) -> tuple[float | None, float | None]:
        for nd in self.nodes:
            if nd["node_id"] == node_id:
                j = np.random.default_rng([self.seed, 17, node_id, self.t]).normal(0, 1.5, 2)
                if nd["far"]:
                    return round(-121.0 + j[0], 1), round(-11.0 + j[1], 1)
                return round(nd["rssi"] + j[0], 1), round(nd["snr"] + j[1], 1)
        return None, None

    # ------------------------------------------------------------ health nodes
    def health_packets(self, t: int, kw_row: np.ndarray) -> list[bytes]:
        """Packets the health nodes transmit at minute t (most minutes: none)."""
        out = []
        for nd in self.nodes:
            if (t - nd["offset"]) % self.capture_every:
                continue
            a = nd["asset"]
            asset = self.site.assets[a]
            running = kw_row[a] > 0.05 * asset.rated_kw
            if not running:
                if t - nd["last_tx"] >= 360:           # heartbeat every 6 h while the motor is off
                    nd["last_tx"] = t
                    nd["seq"] += 1
                    out.append(packet.encode(nd["node_id"], t, nd["seq"], int(nd["battery_mv"]), 28.0, {}, flags=0))
                continue
            rng = np.random.default_rng([self.seed, 13, nd["node_id"], t])
            if nd["far"] and rng.random() < 0.4:      # a weak link loses packets
                nd["last_tx"] = t
                continue
            mis = asset.id in self.params.misaligned
            amp = 0.0
            if nd["bearing_t0"] is not None:           # fault grows: doubles every 3 days, capped
                amp = min(nd["bearing_amp"] * 2.0 ** ((t - nd["bearing_t0"]) / (3.0 * DAY)), 1.5)
            k = 0.03 if nd["loose"] else 1.0           # a cable-tied sensor barely touches the machine
            mv = signals.MachineVib(
                shaft_hz=asset.rpm / 60.0, v1x_mm_s=nd["v1x"] * (2.0 if mis else 1.0) * k,
                v2x_mm_s=(3.3 if mis else nd["v2x"]) * k, noise_g=nd["noise"] * k, bearing_amp_g=amp * k,
                bearing_order=nd["cfg"].orders["bpfi" if nd["bearing_kind"] == "inner" else "bpfo"],
                bearing_kind=nd["bearing_kind"], res_hz=nd["res_hz"])
            fs = signals.SENSORS["IIS3DWB"]["odr"]
            x = signals.synth(rng, fs, CAPTURE_N / fs, mv)
            y, fs = signals.sense(rng, x, fs, "IIS3DWB")
            feat = dsp.extract_features(y, fs, nd["cfg"])
            load = kw_row[a] / (asset.rated_kw / asset.eff)
            hour = (t % DAY) / 60.0
            temp = (27.0 + 4.0 * np.sin((hour - 9.0) / 24.0 * 2 * np.pi) + 24.0 * min(load, 1.1)
                    + (6.0 if mis else 0.0) + 14.0 * min(amp / 0.8, 1.0) + rng.normal(0, 0.5))
            nd["seq"] += 1
            nd["battery_mv"] -= 0.004                  # see sims/battery_model.py for the real projection
            nd["last_tx"] = t
            out.append(packet.encode(nd["node_id"], t, nd["seq"], int(nd["battery_mv"]), temp, feat))
        return out
