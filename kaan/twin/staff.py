"""The people in the simulated factory: who reads a KAAN alert and what they do.

`adoption` is the share of "switch it off" alerts somebody acts on (the deck's
conservative case is 0.40, the moderate case 0.75). Acting means tapping Done
on the phone (an acknowledgement to the gateway) and then actually switching
the motor off - the gateway only credits a saving when it has both.
"""
from __future__ import annotations

import numpy as np

from ..site import DAY, WEEK

IDLE_KINDS = ("break_idle", "after_shift", "overnight")
ZONE_KINDS = ("misalignment", "unbalance", "vibration")


class Staff:
    def __init__(self, twin, link, adoption: float = 0.0, leak_target: float | None = None, seed: int = 1,
                 maintenance: bool = True, shift_pump: bool = True):
        self.twin, self.link = twin, link
        self.adoption = adoption
        self.leak_target = leak_target
        self.maintenance = maintenance
        self.shift_pump = shift_pump
        self.seed = seed
        self.queue: list[tuple[int, str, dict]] = []
        self.log: list[dict] = []

    def _next_sunday(self, t: int, hour: int = 10) -> int:
        ts = (t // WEEK) * WEEK + 6 * DAY + hour * 60
        return ts if ts > t else ts + WEEK

    def on_alerts(self, alerts: list[dict], t: int) -> None:
        # nothing is repaired during the baseline: "change nothing for two weeks"
        hold = self.twin.site.baseline_days * DAY - 1
        for al in alerts:
            kind = al["kind"]
            rng = np.random.default_rng([self.seed, 17, al["id"]])
            if kind in IDLE_KINDS:
                if rng.random() < self.adoption:
                    lo, hi = {"break_idle": (2, 4), "after_shift": (4, 12), "overnight": (8, 25)}[kind]
                    self.queue.append((t + int(rng.integers(lo, hi + 1)), "switch_off", al))
            elif kind == "leak":
                if self.leak_target is not None:
                    self.queue.append(((t // DAY + 3) * DAY + 10 * 60, "leak_walk", al))
            elif kind in ZONE_KINDS:
                if self.maintenance:
                    self.queue.append((self._next_sunday(max(t, hold)), "align", al))
            elif kind == "bearing":
                if self.maintenance:
                    self.queue.append((self._next_sunday(max(t + 4 * DAY, hold)), "bearing", al))
            elif kind == "drawing_more":
                if self.maintenance:
                    self.queue.append((self._next_sunday(t), "repair", al))
            elif kind == "peak_shift":
                if self.shift_pump:
                    self.queue.append(((t // DAY + 1) * DAY + 8 * 60, "shift_pump", al))

    def tick(self, t: int) -> None:
        if not self.queue:
            return
        due = [q for q in self.queue if q[0] <= t]
        if not due:
            return
        self.queue = [q for q in self.queue if q[0] > t]
        for _, what, al in due:
            self.do(what, al, t)

    def do(self, what: str, al: dict, t: int, by: str | None = None) -> bool:
        aid, asset = al["id"], al["asset_id"]
        tw = self.twin
        if what == "switch_off":
            if not tw.is_on(asset):
                return False                       # it had already stopped by itself: nothing to claim
            self.link.ack(aid, by or "shift supervisor")
            tw.switch_off(asset)
        elif what == "leak_walk":
            tw.set_leak_ratio(self.leak_target if self.leak_target is not None else 0.18)
            self.link.ack(aid, by or "maintenance")
        elif what == "align":
            tw.fix_alignment(asset)
            self.link.ack(aid, by or "maintenance")
        elif what == "bearing":
            tw.replace_bearing(asset)
            self.link.ack(aid, by or "maintenance")
        elif what == "repair":
            tw.set_extra_draw(asset, 1.0)
            self.link.ack(aid, by or "maintenance")
        elif what == "shift_pump":
            tw.set_tank_start(11 * 60)
            self.link.ack(aid, by or "owner")
        else:
            return False
        self.log.append({"t": t, "what": what, "asset": asset, "alert": aid})
        return True

    def act_now(self, al: dict, t: int, by: str = "you (demo)") -> bool:
        """The person holding the phone acts on this alert right now."""
        kind = al["kind"]
        what = ("switch_off" if kind in IDLE_KINDS else "leak_walk" if kind == "leak" else
                "align" if kind in ZONE_KINDS else "bearing" if kind == "bearing" else
                "repair" if kind == "drawing_more" else "shift_pump" if kind == "peak_shift" else None)
        self.queue = [q for q in self.queue if q[2]["id"] != al["id"]]
        if what is None:
            self.link.ack(al["id"], by)
            return True
        return self.do(what, al, t, by)
