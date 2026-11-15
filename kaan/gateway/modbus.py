"""Read-only Modbus TCP server: how EcoStruxure (or any SCADA) reads KAAN.

Function codes 0x03 (holding) and 0x04 (input) return the same registers.
Every write function is refused with exception 0x01 - KAAN never controls a
motor, and nothing on the network can change it through this port.

Register map (0-based addresses, 16-bit unsigned, 32-bit values high word first)

  Site block
     0      magic 0x4B41 ("KA")            1      map version
     2      number of motors               3      site day number (Day 1 = start of baseline)
     4      minute of day                  5      mode: 0 production, 1 break, 2 shut
     6-7    site power, kW x100            8-9    energy today, kWh x10
    10      energy-per-unit index x10, verified (1000 = baseline; 65535 = baseline not finished)
    11-12   verified kWh saved x10        13-14   verified CO2 avoided, kg
    15      open alerts

  Motor block, 20 registers each, motor n (0-based) starts at 100 + 20 n
    +0      state: 0 off, 1 running with nothing to do, 2 running
    +1      power, kW x100                 +2     power factor x1000
    +3-4    energy, kWh x10                +5-6   non-productive energy, kWh x10
    +7-8    verified kWh saved x10         +9     health index 0-100 (65535 = no health node)
    +10     anomaly score 0-100            +11    vibration velocity, mm/s RMS x100 (65535 = n/a)
    +12     ISO 20816 zone 1-4 = A-D       +13    bearing temperature, degC x10 (65535 = n/a)
    +14     bearing envelope ratio x100    +15    open alerts on this motor
    +16     rated power, kW x10
"""
from __future__ import annotations

import socket
import socketserver
import struct
import threading

from ..site import DAY

NA = 0xFFFF
ASSET_BASE, ASSET_SIZE = 100, 20


def _u16(v) -> int:
    return int(min(max(round(float(v)), 0), 0xFFFF))


def _u32(v) -> tuple[int, int]:
    n = int(min(max(round(float(v)), 0), 0xFFFFFFFF))
    return (n >> 16) & 0xFFFF, n & 0xFFFF


def build_registers(eng) -> list[int]:
    """Snapshot the engine into the register image."""
    with eng.lock:
        reg = [0] * (ASSET_BASE + ASSET_SIZE * eng.A)
        t = max(eng.t, 0)
        tot = eng.ledger.totals()
        reg[0], reg[1], reg[2] = 0x4B41, 1, eng.A
        reg[3], reg[4], reg[5] = t // DAY + 1, t % DAY, eng.site.mode(t)
        reg[6], reg[7] = _u32(eng.kw.sum() * 100)
        reg[8], reg[9] = _u32((eng.cur.kwh.sum() if eng.cur else 0) * 10)
        if eng.baseline is None:
            reg[10] = NA
        else:
            actual = sum(g.kwh.sum() for d, g in eng.days.items() if d >= eng.site.baseline_days)
            reg[10] = _u16(1000 * (1 - tot["kwh"] / (actual + tot["kwh"]))) if actual + tot["kwh"] > 0 else 1000
        reg[11], reg[12] = _u32(tot["kwh"] * 10)
        reg[13], reg[14] = _u32(tot["t_co2"] * 1000)
        reg[15] = sum(a["status"] == "open" for a in eng.alerts)
        open_by: dict[int, int] = {}
        for al in eng.alerts:
            if al["status"] == "open":
                open_by[al["asset"]] = open_by.get(al["asset"], 0) + 1
        for a in range(eng.A):
            b = ASSET_BASE + ASSET_SIZE * a
            h = eng.health.get(a)
            reg[b] = 0 if not eng.on[a] else (1 if eng.nonprod[a] else 2)
            reg[b + 1] = _u16(eng.kw[a] * 100)
            reg[b + 2] = _u16(eng.pf[a] * 1000)
            reg[b + 3], reg[b + 4] = _u32(eng.kwh_total[a] * 10)
            reg[b + 5], reg[b + 6] = _u32(eng.waste_total[a] * 10)
            reg[b + 7], reg[b + 8] = _u32(eng.ledger.by_asset.get(eng.ids[a], 0.0) * 10)
            reg[b + 9] = _u16(h.health) if h and h.health is not None else NA
            reg[b + 10] = _u16(eng.anomaly_score(a))
            last = h.last if h else None
            reg[b + 11] = _u16(last["vel_rms"] * 100) if last else NA
            reg[b + 12] = (" ABCD".index(h.zone) if h and h.zone else 0)
            reg[b + 13] = _u16(last["temp_c"] * 10) if last else NA
            reg[b + 14] = _u16(last["env_max"] * 100) if last else 0
            reg[b + 15] = open_by.get(a, 0)
            reg[b + 16] = _u16(eng.rated[a] * 10)
        return reg


def describe(eng) -> list[dict]:
    """Human-readable view of the live register image (for the dashboard)."""
    reg = build_registers(eng)
    site = [("0", "magic", f"0x{reg[0]:04X}"), ("3", "site day", reg[3]), ("4", "minute of day", reg[4]),
            ("5", "mode", reg[5]), ("6-7", "site kW x100", (reg[6] << 16) | reg[7]),
            ("8-9", "kWh today x10", (reg[8] << 16) | reg[9]), ("10", "energy/unit index x10", reg[10]),
            ("11-12", "verified kWh saved x10", (reg[11] << 16) | reg[12]),
            ("13-14", "verified kg CO2", (reg[13] << 16) | reg[14]), ("15", "open alerts", reg[15])]
    out = [{"addr": a, "name": n, "value": v, "block": "site"} for a, n, v in site]
    for a in range(eng.A):
        b = ASSET_BASE + ASSET_SIZE * a
        out.append({"block": eng.ids[a], "addr": f"{b}-{b + 16}", "name": eng.site.assets[a].name,
                    "value": reg[b:b + 17]})
    return out


class _Handler(socketserver.BaseRequestHandler):
    def _recv(self, n: int) -> bytes | None:
        buf = b""
        while len(buf) < n:
            chunk = self.request.recv(n - len(buf))
            if not chunk:
                return None
            buf += chunk
        return buf

    def handle(self) -> None:
        self.request.settimeout(60)
        try:
            while True:
                head = self._recv(7)
                if head is None:
                    return
                tid, pid, length, unit = struct.unpack(">HHHB", head)
                if pid != 0 or not 2 <= length <= 253:
                    return
                pdu = self._recv(length - 1)
                if pdu is None:
                    return
                resp = self.server.respond(pdu)
                self.request.sendall(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)
        except (socket.timeout, ConnectionError, OSError):
            return


class ModbusServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, engine, host: str = "0.0.0.0", port: int = 5020):
        self.engine = engine
        self.requests_served = 0
        super().__init__((host, port), _Handler)

    def respond(self, pdu: bytes) -> bytes:
        fc = pdu[0]
        if fc not in (3, 4):
            return bytes([fc | 0x80, 0x01])              # illegal function: read-only device
        if len(pdu) != 5:
            return bytes([fc | 0x80, 0x03])
        start, qty = struct.unpack(">HH", pdu[1:5])
        if not 1 <= qty <= 125:
            return bytes([fc | 0x80, 0x03])
        reg = build_registers(self.engine)
        if start + qty > len(reg):
            return bytes([fc | 0x80, 0x02])              # illegal data address
        self.requests_served += 1
        return bytes([fc, 2 * qty]) + struct.pack(f">{qty}H", *reg[start:start + qty])

    def start(self) -> threading.Thread:
        th = threading.Thread(target=self.serve_forever, name="kaan-modbus", daemon=True)
        th.start()
        return th


def read_registers(host: str, port: int, start: int, qty: int, fc: int = 3, unit: int = 1, timeout: float = 3.0) -> list[int]:
    """Minimal Modbus TCP client (used by the tests and tools/modbus_read.py)."""
    with socket.create_connection((host, port), timeout=timeout) as s:
        s.sendall(struct.pack(">HHHBBHH", 1, 0, 6, unit, fc, start, qty))
        head = b""
        while len(head) < 9:
            chunk = s.recv(9 - len(head))
            if not chunk:
                raise ConnectionError("connection closed")
            head += chunk
        _tid, _pid, _length, _unit, rfc, n = struct.unpack(">HHHBBB", head)
        if rfc & 0x80:
            raise IOError(f"Modbus exception {n} for function {fc}")
        data = b""
        while len(data) < n:
            data += s.recv(n - len(data))
        return list(struct.unpack(f">{n // 2}H", data))
