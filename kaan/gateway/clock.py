"""Is the gateway's clock telling the truth?

Every reading that arrives without its own time is stamped with the gateway's clock, and every
saving is credited by minute. A Raspberry Pi has no battery-backed clock and this gateway has no
internet to set it. After a power cut it boots with the time it last saved (fake-hwclock), which can
be hours or days behind. Readings stamped in the past are then dropped as duplicates, and the
dashboard looks as if every meter has gone silent. A clock that leaps forward ages every open alert
and can end a baseline early.

The fix is hardware: a DS3231 real-time clock module (about Rs 150, I2C, coin cell) on the Pi. This
module is the safety net: it watches wall time against the monotonic clock, flags a clock that was
never set, counts readings that arrive stamped in the past, and tells the person on the Kit status card what happened.
"""
from __future__ import annotations

import datetime as dt
import time
from collections import deque

JUMP_S = 120


class ClockGuard:
    def __init__(self, min_year: int = 2026):
        self.min_year = min_year
        self.events: deque = deque(maxlen=20)
        self._rebase()

    def _rebase(self) -> None:
        self.wall0, self.mono0 = time.time(), time.monotonic()

    def check(self) -> None:
        wall = time.time()
        drift = wall - (self.wall0 + time.monotonic() - self.mono0)
        if abs(drift) >= JUMP_S:
            self.events.appendleft({"at": dt.datetime.fromtimestamp(wall).strftime("%d %b %H:%M"),
                                    "jump_min": round(drift / 60.0, 1)})
            self._rebase()

    def status(self, eng=None) -> dict:
        self.check()
        now = dt.datetime.now()
        never_set = now.year < self.min_year
        rejected = getattr(eng, "stale_minutes", 0) if eng is not None else 0
        ok = not never_set and not self.events and rejected == 0
        if never_set:
            msg = f"The clock reads {now:%Y}. It was never set: set it, and fit the DS3231 clock module."
        elif self.events:
            e = self.events[0]
            msg = (f"The clock jumped {'back' if e['jump_min'] < 0 else 'forward'} {abs(e['jump_min']):g} min at {e['at']}. "
                   "Fit the DS3231 clock module so a power cut cannot do this.")
        elif rejected:
            msg = f"{rejected} minute(s) of readings arrived stamped earlier than ones already processed and were set aside."
        else:
            msg = "Clock steady."
        return {"ok": ok, "now": now.strftime("%d %b %Y %H:%M"), "never_set": never_set, "events": list(self.events),
                "rejected_minutes": rejected, "message": msg}
