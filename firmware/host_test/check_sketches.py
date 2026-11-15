"""Syntax-check the three firmware sketches on a PC.

    python firmware/host_test/check_sketches.py

Each sketch is parsed by g++ against the hand-written stand-in headers in stubs/. That catches
syntax and type errors in OUR code. It does not prove the real Arduino core, RadioLib or ATM90E32
library have exactly these signatures, and it does not link or run anything: only a PlatformIO
build and a board do that.
"""
from __future__ import annotations

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, ".."))
SKETCHES = ["health_node", "panel_node", "lora_receiver"]


def main() -> int:
    bad = 0
    for name in SKETCHES:
        src = os.path.join(FW, name, "src", "main.cpp")
        cmd = ["g++", "-std=gnu++11", "-fsyntax-only", "-Wall", "-Wextra", "-I" + os.path.join(HERE, "stubs"),
               "-I" + os.path.join(FW, "common"), src]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        if r.returncode == 0 and not out:
            print(f"{name:<14} parses cleanly, no warnings")
        elif r.returncode == 0:
            print(f"{name:<14} parses, with warnings:\n{out}")
        else:
            bad += 1
            print(f"{name:<14} FAILED:\n{out}")
    print("\nchecked against stand-in headers, not the real libraries" + ("" if not bad else "  -  FIX THE ERRORS ABOVE"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
