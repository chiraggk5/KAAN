"""Text messages for the alerts that cannot wait for someone to open the dashboard.

The gateway has no internet, on purpose. A GSM modem (SIM800C / Quectel EC200, about Rs 600-1,500, on
a USB serial port) sends plain SMS, which reach every phone in the factory, smart or not, and the
owner's phone at home at 23:00 when the cooling tower has been left on.

Who gets what is in the site file (`recipients`): each person lists the alert kinds they want,
plus "critical" (any critical alert) and "daily" (a one-line day summary after the plant shuts).
Limits stop a bad night from becoming 40 messages: at most 4 an hour and 12 a day per person, and the
same alert on the same motor at most once in 12 hours. Everything sent, held or failed is kept in an
outbox the dashboard shows.

Modems: SimModem only records (the demo, and any gateway with no modem fitted). SerialModem speaks
AT commands over pyserial (optional: pip install pyserial). Messages go as one SMS segment: 160
characters in English, 70 in Hindi or Tamil (UCS-2), trimmed if longer. Multi-part messages need PDU
mode and are not written yet.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from ..site import DAY
from . import i18n

PER_HOUR, PER_DAY, REPEAT_MIN = 4, 12, 12 * 60
_DAILY = {"en": "KAAN {day}: wasted {waste} running idle; saved {saved}; {n} alert(s) open.",
          "hi": "KAAN {day}: बिना काम {waste} बर्बाद; {saved} बचत; {n} अलर्ट खुले।",
          "ta": "KAAN {day}: வேலையின்றி {waste} வீண்; {saved} சேமிப்பு; {n} எச்சரிக்கை திறந்துள்ளது."}


def fits_gsm7(text: str) -> bool:
    return all(ord(c) < 128 for c in text)


def trim(text: str) -> str:
    n = 160 if fits_gsm7(text) else 70
    return text if len(text) <= n else text[: n - 1] + "…"


class SimModem:
    name = "simulated (no modem fitted)"

    def send(self, phone: str, text: str) -> tuple[bool, str]:
        return True, "recorded only"


class SerialModem:
    """SIM800 / EC200 family over a serial port, text mode."""

    def __init__(self, port: str, baud: int = 115200):
        import serial                                    # pip install pyserial
        self.ser = serial.Serial(port, baud, timeout=2)
        self.name = f"GSM modem on {port}"
        self._cmd("AT")
        self._cmd("AT+CMGF=1")

    def _cmd(self, c: str, wait: bytes = b"OK", timeout: float = 5.0) -> bytes:
        self.ser.reset_input_buffer()
        self.ser.write((c + "\r").encode())
        buf, end = b"", time.time() + timeout
        while time.time() < end:
            buf += self.ser.read(self.ser.in_waiting or 1)
            if wait in buf or b"ERROR" in buf:
                break
        if b"ERROR" in buf:
            raise IOError(f"{c}: {buf!r}")
        return buf

    def send(self, phone: str, text: str) -> tuple[bool, str]:
        try:
            if fits_gsm7(text):
                self._cmd('AT+CSCS="GSM"')
                self._cmd("AT+CSMP=17,167,0,0")
                num, body = phone, text
            else:                                        # Hindi, Tamil: UCS-2, hex-encoded
                self._cmd('AT+CSCS="UCS2"')
                self._cmd("AT+CSMP=17,167,0,8")
                num, body = phone.encode("utf-16-be").hex().upper(), text.encode("utf-16-be").hex().upper()
            self._cmd(f'AT+CMGS="{num}"', wait=b">")
            self.ser.write(body.encode() + b"\x1a")
            buf, end = b"", time.time() + 30
            while time.time() < end and b"OK" not in buf and b"ERROR" not in buf:
                buf += self.ser.read(self.ser.in_waiting or 1)
            return (b"+CMGS" in buf and b"OK" in buf), buf.decode(errors="replace").strip()[-60:]
        except Exception as exc:                         # a modem fault must never stop the gateway
            return False, str(exc)


class Notifier:
    def __init__(self, eng, modem=None):
        self.eng = eng
        self.modem = modem or SimModem()
        self.last_id = len(eng.alerts) and eng.alerts[-1]["id"]       # never text old alerts after a restart
        self.outbox: deque = deque(maxlen=400)
        self.sent_at: dict[str, deque] = {}
        self.last_pair: dict[tuple, int] = {}
        self.daily_done: set[int] = set()
        self.lock = threading.Lock()
        self._stop = False

    # ------------------------------------------------------------- decisions
    @staticmethod
    def wants(r: dict, al: dict) -> bool:
        send = set(r.get("send", []))
        return al["kind"] in send or ("critical" in send and al["severity"] == "critical")

    def _allowed(self, phone: str, t: int, key: tuple) -> str | None:
        q = self.sent_at.setdefault(phone, deque())
        while q and t - q[0] >= DAY:
            q.popleft()
        if key in self.last_pair and t - self.last_pair[key] < REPEAT_MIN:
            return "same alert sent less than 12 h ago"
        if sum(1 for x in q if t - x < 60) >= PER_HOUR:
            return f"limit of {PER_HOUR} an hour"
        if len(q) >= PER_DAY:
            return f"limit of {PER_DAY} a day"
        return None

    def _queue(self, r: dict, text: str, t: int, key: tuple, ref: str) -> dict:
        phone = r.get("phone", "")
        why = self._allowed(phone, t, key)
        item = {"t": t, "when": self.eng.site.label(t), "to": r.get("name", phone), "phone": phone, "text": trim(text),
                "ref": ref, "status": "held" if why else "queued", "note": why or ""}
        if not why:
            self.sent_at[phone].append(t)
            self.last_pair[key] = t
        self.outbox.appendleft(item)
        return item

    def poll(self) -> int:
        eng = self.eng
        todo = []
        with eng.lock:
            s, t = eng.site, max(eng.t, 0)
            new = [a for a in eng.alerts if a["id"] > self.last_id]
            if new:
                self.last_id = new[-1]["id"]
            with self.lock:
                for r in s.recipients:
                    groups: dict[str, list] = {}         # three motors left on after the shift = one message, not three
                    for al in new:
                        if self.wants(r, al):
                            groups.setdefault(al["kind"], []).append(al)
                    for kind, als in groups.items():
                        lang = r.get("lang", "en")
                        live = [al for al in als if self._allowed(r.get("phone", ""), t, (r.get("phone"), al["asset"], kind)) is None
                                or len(als) == 1]
                        if not live:
                            continue
                        xs = [s.assets[al["asset"]] for al in live]
                        ids = ", ".join(x.id for x in xs)
                        title = i18n.render(live[0], xs[0].name if len(xs) == 1 else ids, lang)["title"]
                        text = f"KAAN {ids}: {title}"
                        if len(xs) == 1 and xs[0].location and len(trim(text)) == len(text):
                            longer = f"KAAN {ids} ({xs[0].location}): {title}"
                            text = longer if len(trim(longer)) == len(longer) else text
                        item = self._queue(r, text, t, (r.get("phone"), live[0]["asset"], kind), "alert " + ", ".join(str(al["id"]) for al in live))
                        if item["status"] == "queued":
                            for al in live[1:]:
                                self.last_pair[(r.get("phone"), al["asset"], kind)] = t
                        todo.append(item)
                day = t // DAY
                if t % DAY >= 22 * 60 + 30 and day not in self.daily_done and t >= DAY // 2:
                    self.daily_done.add(day)
                    from .views import _rs
                    today = eng.cur
                    n_open = sum(a["status"] == "open" for a in eng.alerts)
                    saved = sum(r["rupees_saved"] for r in eng.ledger.rows if r["t_start"] >= day * DAY)
                    for r in s.recipients:
                        if "daily" in r.get("send", []):
                            txt = _DAILY.get(r.get("lang", "en"), _DAILY["en"]).format(
                                day=s.datetime(t).strftime("%d %b"), waste=_rs(today.np_cost.sum() if today else 0),
                                saved=_rs(saved), n=n_open)
                            todo.append(self._queue(r, txt, t, (r.get("phone"), "daily", day), "day summary"))
        for item in todo:                                # the modem can take seconds: never hold the engine lock
            if item["status"] == "queued":
                ok, info = self.modem.send(item["phone"], item["text"])
                item["status"], item["note"] = ("sent" if ok else "failed"), info
        return len(todo)

    def state(self) -> dict:
        with self.lock:
            return {"modem": self.modem.name, "recipients": [{k: r.get(k) for k in ("name", "phone", "lang", "send")}
                                                              for r in self.eng.site.recipients],
                    "limits": {"per_hour": PER_HOUR, "per_day": PER_DAY, "repeat_hours": REPEAT_MIN // 60},
                    "outbox": list(self.outbox)[:60]}

    # ------------------------------------------------------------- thread
    def start(self, every_s: float = 2.0) -> None:
        def loop():
            while not self._stop:
                try:
                    self.poll()
                except Exception:                        # keep texting even if one round fails
                    pass
                time.sleep(every_s)
        threading.Thread(target=loop, name="kaan-sms", daemon=True).start()

    def stop(self) -> None:
        self._stop = True
