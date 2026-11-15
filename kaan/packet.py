"""The KAAN health packet: 45 bytes, little-endian, CRC-16/CCITT-FALSE.

India's IN865 LoRaWAN band caps the payload at 51 bytes at the slowest data
rates (115 / 222 bytes at faster ones), so the health node sends features only.
The same layout is implemented in firmware/common/kaan_packet.c.

 off  size  field        unit / scale
   0   1    version      0x01
   1   2    node_id
   3   4    t_min        minutes since the site epoch (set at join)
   7   2    seq
   9   2    battery_mv
  11   2    temp_c       0.01 degC, signed
  13   2    vel_rms      0.001 mm/s
  15   2    vel_1x       0.001 mm/s
  17   2    vel_2x       0.001 mm/s
  19   2    acc_rms      0.1 mg
  21   2    acc_peak     1 mg
  23   2    crest        0.01
  25   2    kurtosis     0.01
  27   2    shaft_hz     0.01 Hz
  29   2    hf_rms       0.01 mg
  31   2    env_floor    0.001 mg
  33   2    bpfo         0.01 (ratio to env_floor)
  35   2    bpfi         0.01
  37   2    bsf          0.01
  39   2    ftf          0.01
  41   2    flags        bit0 motor running, bit1 low battery, bit2 sensor fault
  43   2    crc16        over bytes 0..42
"""
from __future__ import annotations

import struct

VERSION = 1
_FMT = "<BHIHHh" + "H" * 14 + "H"
SIZE = struct.calcsize(_FMT) + 2
assert SIZE == 45 and SIZE <= 51

FLAG_RUNNING = 1
FLAG_LOW_BATTERY = 2
FLAG_SENSOR_FAULT = 4

# (name, scale) in wire order after temp_c
_FIELDS = [
    ("vel_rms", 1000.0), ("vel_1x", 1000.0), ("vel_2x", 1000.0),
    ("acc_rms", 10000.0), ("acc_peak", 1000.0), ("crest", 100.0), ("kurtosis", 100.0),
    ("shaft_hz", 100.0), ("hf_rms", 100000.0), ("env_floor", 1000000.0),
    ("bpfo", 100.0), ("bpfi", 100.0), ("bsf", 100.0), ("ftf", 100.0),
]


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _u16(v: float) -> int:
    return int(min(max(round(v), 0), 65535))


def encode(node_id: int, t_min: int, seq: int, battery_mv: int, temp_c: float,
           feat: dict[str, float], flags: int = FLAG_RUNNING) -> bytes:
    vals = [_u16(feat.get(name, 0.0) * scale) for name, scale in _FIELDS]
    body = struct.pack(_FMT, VERSION, node_id & 0xFFFF, t_min & 0xFFFFFFFF, seq & 0xFFFF,
                       _u16(battery_mv), int(min(max(round(temp_c * 100), -32768), 32767)),
                       *vals, flags & 0xFFFF)
    return body + struct.pack("<H", crc16(body))


def decode(raw: bytes) -> dict:
    if len(raw) != SIZE:
        raise ValueError(f"health packet must be {SIZE} bytes, got {len(raw)}")
    body, (crc,) = raw[:-2], struct.unpack("<H", raw[-2:])
    if crc16(body) != crc:
        raise ValueError("health packet CRC mismatch")
    u = struct.unpack(_FMT, body)
    if u[0] != VERSION:
        raise ValueError(f"unsupported health packet version {u[0]}")
    out = {"node_id": u[1], "t_min": u[2], "seq": u[3], "battery_mv": u[4], "temp_c": u[5] / 100.0}
    for (name, scale), v in zip(_FIELDS, u[6:20]):
        out[name] = v / scale
    out["flags"] = u[20]
    return out
