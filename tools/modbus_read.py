"""Read the KAAN gateway over Modbus TCP, the way a SCADA or Power Monitoring Expert would.

    python tools/modbus_read.py [host] [port]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from kaan.gateway.modbus import ASSET_BASE, ASSET_SIZE, read_registers  # noqa: E402


def u32(r: list[int], i: int) -> int:
    return (r[i] << 16) | r[i + 1]


def na(v: int, d: int) -> str:
    return "-" if v == 0xFFFF else f"{v / d:.{0 if d == 1 else 2}f}"


def main() -> None:
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 5020
    s = read_registers(host, port, 0, 16)
    if s[0] != 0x4B41:
        sys.exit(f"not a KAAN gateway (magic 0x{s[0]:04X})")
    idx = "baseline not finished" if s[10] == 0xFFFF else f"{s[10] / 10:.1f}"
    mode = ["production", "break", "shut"][s[5]]
    print(f"KAAN gateway at {host}:{port}  map v{s[1]}  {s[2]} motors  day {s[3]} {s[4] // 60:02d}:{s[4] % 60:02d}  mode {mode}")
    print(f"site {u32(s, 6) / 100:.1f} kW   today {u32(s, 8) / 10:.0f} kWh   energy-per-unit index {idx}   "
          f"verified saved {u32(s, 11) / 10:.0f} kWh, {u32(s, 13)} kg CO2   open alerts {s[15]}")
    print()
    print(f"{'reg':>5}  {'state':<8}{'kW':>8}{'PF':>7}{'kWh':>10}{'wasted':>9}{'saved':>8}{'health':>8}{'anom':>6}{'mm/s':>7}  zone")
    for n in range(s[2]):
        b = ASSET_BASE + ASSET_SIZE * n
        r = read_registers(host, port, b, 17, fc=4)
        state = ["off", "idle", "running"][r[0]]
        zone = " ABCD"[r[12]].strip() or "-"
        print(f"{b:>5}  {state:<8}{r[1] / 100:>8.2f}{r[2] / 1000:>7.2f}{u32(r, 3) / 10:>10.0f}"
              f"{u32(r, 5) / 10:>9.0f}{u32(r, 7) / 10:>8.0f}{na(r[9], 1):>8}{r[10]:>6}{na(r[11], 100):>7}  {zone}")
    print()
    try:
        read_registers(host, port, 0, 1, fc=6)
        print("WARNING: the gateway accepted a write function")
    except IOError as exc:
        print(f"write attempt refused, as it should be: {exc}")


if __name__ == "__main__":
    main()
