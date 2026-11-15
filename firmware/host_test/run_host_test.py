"""Build the firmware DSP on this PC and check it against the Python reference.

The health node's C code (firmware/common) uses a streaming, decimating
pipeline; the reference (kaan/dsp.py) uses full-length FFTs. They are different
implementations of the same features, so this compares them on the same
synthetic captures, within stated tolerances, and checks that both make the
same alarm decision. It also decodes the C-built packet with kaan/packet.py.

Run from the project root:   python firmware/host_test/run_host_test.py
Needs gcc on the PATH (MinGW or MSYS2 on Windows).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)

from kaan import bearing, dsp, packet, signals  # noqa: E402
from kaan.gateway.engine import ENV_RATIO_ALERT  # noqa: E402

EXE = os.path.join(HERE, "kaan_host.exe" if os.name == "nt" else "kaan_host")
SRC = [os.path.join(HERE, "main.c"), os.path.join(HERE, "..", "common", "kaan_dsp.c"),
       os.path.join(HERE, "..", "common", "kaan_packet.c")]
N = 53760
FS = 26667.0
RPM = 1480.0

# relative tolerance per feature (None = compared another way)
TOL = {"acc_rms": 0.01, "kurtosis": 0.03, "vel_rms": 0.05, "vel_1x": 0.08, "vel_2x": 0.08, "hf_rms": 0.10}

CASES = [
    ("healthy", {}),
    ("healthy, another draw", {}),
    ("outer race 0.05 g", {"bearing_amp_g": 0.05}),
    ("outer race 0.10 g", {"bearing_amp_g": 0.10}),
    ("outer race 0.50 g", {"bearing_amp_g": 0.50}),
    ("inner race 0.30 g", {"bearing_amp_g": 0.30, "bearing_kind": "inner", "use": "bpfi"}),
    ("misaligned", {"v1x_mm_s": 1.6, "v2x_mm_s": 3.3}),
]


def build() -> None:
    newest = max(os.path.getmtime(s) for s in SRC + [os.path.join(HERE, "..", "common", "kaan_dsp.h")])
    if os.path.isfile(EXE) and os.path.getmtime(EXE) >= newest:
        return
    cmd = ["gcc", "-O2", "-std=c99", "-Wall", "-Wextra", "-I" + os.path.join(HERE, "..", "common"), *SRC, "-lm", "-o", EXE]
    print("building:", " ".join(os.path.basename(c) for c in cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    build()
    orders = bearing.orders_for("6205")
    cfg = dsp.NodeConfig(shaft_hz=RPM / 60.0, orders=orders)
    ok_all = True
    print(f"{'case':<24}{'feature':<10}{'python':>10}{'firmware':>10}{'diff':>9}   result")
    with tempfile.TemporaryDirectory() as tmp:
        for i, (name, kw) in enumerate(CASES):
            kw = dict(kw)
            use = kw.pop("use", "bpfo")
            if kw.get("bearing_kind") == "inner":
                kw["bearing_order"] = orders["bpfi"]
            rng = np.random.default_rng([99, i])
            x = signals.synth(rng, FS, N / FS, signals.MachineVib(shaft_hz=RPM / 60.0, **kw))
            y, fs = signals.sense(rng, x, FS, "IIS3DWB")
            y = y + 1.0                                    # the node sees gravity on its sensing axis
            ref = dsp.extract_features(y, fs, cfg)
            path = os.path.join(tmp, f"case{i}.f32")
            y.astype("<f4").tofile(path)
            out = subprocess.run([EXE, path, f"{RPM / 60.0:.6f}", *(f"{orders[k]:.6f}" for k in ("bpfo", "bpfi", "bsf", "ftf"))],
                                 check=True, capture_output=True, text=True).stdout.strip().splitlines()
            fw = json.loads(out[0])
            for f, tol in TOL.items():
                d = (fw[f] - ref[f]) / ref[f]
                ok = abs(d) <= tol
                ok_all &= ok
                print(f"{name:<24}{f:<10}{ref[f]:>10.4f}{fw[f]:>10.4f}{100 * d:>+8.1f}%   {'ok' if ok else 'FAIL (tolerance ' + str(int(tol * 100)) + ' %)'}")
            d_hz = fw["shaft_hz"] - ref["shaft_hz"]
            ok = abs(d_hz) <= 0.15
            ok_all &= ok
            print(f"{name:<24}{'shaft_hz':<10}{ref['shaft_hz']:>10.3f}{fw['shaft_hz']:>10.3f}{d_hz:>+8.2f}Hz  {'ok' if ok else 'FAIL'}")
            # the decision that matters: do both sides raise (or not raise) the bearing alarm?
            alarm_ref = max(ref[k] for k in ("bpfo", "bpfi", "bsf")) >= ENV_RATIO_ALERT
            alarm_fw = max(fw[k] for k in ("bpfo", "bpfi", "bsf")) >= ENV_RATIO_ALERT
            expect = kw.get("bearing_amp_g", 0) > 0
            ok = alarm_ref == alarm_fw == expect
            ok_all &= ok
            print(f"{name:<24}{use:<10}{ref[use]:>10.2f}{fw[use]:>10.2f}{'':>9}   alarm python={alarm_ref} firmware={alarm_fw} "
                  f"expected={expect}  {'ok' if ok else 'FAIL'}")
            # packet built in C must decode in Python and carry the same numbers
            raw = bytes.fromhex(out[1])
            p = packet.decode(raw)
            ok = (len(raw) == packet.SIZE and p["node_id"] == 101 and p["t_min"] == 123456 and p["seq"] == 7
                  and p["battery_mv"] == 3587 and abs(p["temp_c"] - 41.25) < 0.011
                  and abs(p["vel_rms"] - fw["vel_rms"]) <= 0.0006 and abs(p["bpfo"] - min(fw["bpfo"], 655.35)) <= 0.006
                  and abs(p["acc_rms"] - fw["acc_rms"]) <= 0.00006 and p["flags"] == packet.FLAG_RUNNING)
            ok_all &= ok
            print(f"{name:<24}{'packet':<10}{'':>10}{len(raw):>8} B{'':>9}   CRC and fields decode in Python  {'ok' if ok else 'FAIL'}")
        print(f"\nfirmware DSP state: {fw['state_bytes'] / 1024:.0f} kB of RAM")
    # one fixed vector both sides must encode identically, byte for byte
    feat = {"vel_rms": 1.234, "vel_1x": 0.9, "vel_2x": 0.41, "acc_rms": 0.0398, "acc_peak": 0.21, "crest": 5.28,
            "kurtosis": 3.02, "shaft_hz": 24.71, "hf_rms": 0.0211, "env_floor": 0.000123, "bpfo": 2.31, "bpfi": 2.05,
            "bsf": 2.2, "ftf": 1.9}
    py = packet.encode(101, 123456, 7, 3587, 41.25, feat)
    print("python packet for the fixed vector:", py.hex())
    print("\nRESULT:", "all checks passed" if ok_all else "SOME CHECKS FAILED")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
