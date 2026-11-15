"""Turn a local HTML page into a PNG or a PDF with headless Chrome or Edge.

    python tools/render_page.py submission/src/architecture.html out.png --size 1600x1000 --scale 2
    python tools/render_page.py submission/src/deck.html out.pdf

Used to build the architecture diagram and the presentation deck from their HTML sources.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]


def render(src: str, out: str, size: str = "1600x1000", scale: float = 2.0, budget: int = 3000) -> None:
    exe = next((b for b in BROWSERS if os.path.isfile(b)), None)
    if exe is None:
        sys.exit("no Chrome or Edge found; edit BROWSERS in tools/render_page.py")
    url = src if "://" in src else pathlib.Path(src).resolve().as_uri()
    out = os.path.abspath(out)
    profile = tempfile.mkdtemp(prefix="kaan-render-")
    w, h = size.lower().split("x")
    cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={profile}", f"--virtual-time-budget={budget}", "--allow-file-access-from-files"]
    if out.lower().endswith(".pdf"):
        cmd += ["--no-pdf-header-footer", f"--print-to-pdf={out}"]
    else:
        cmd += [f"--window-size={w},{h}", f"--force-device-scale-factor={scale}", f"--screenshot={out}"]
    try:
        subprocess.run(cmd + [url], capture_output=True, timeout=180)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not os.path.isfile(out) or os.path.getsize(out) < 2000:
        sys.exit(f"rendering failed: {out}")
    print(f"{out}  ({os.path.getsize(out) / 1024:.0f} kB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--size", default="1600x1000")
    ap.add_argument("--scale", type=float, default=2.0)
    a = ap.parse_args()
    render(a.src, a.out, a.size, a.scale)
