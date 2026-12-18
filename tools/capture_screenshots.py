"""Take the prototype's screenshots automatically, so they can be regenerated after any change.

    python tools/capture_screenshots.py            -> submission/screenshots/*.png and a zip

It starts its own demo gateway on a spare port, walks the simulated factory through the story
(day 1 alert, baseline, first break after the baseline, the bearing fault, day 26), pauses at each
point and photographs the dashboard with headless Chrome or Edge. Nothing here is mocked: every
picture is the real dashboard rendering the real gateway's data.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "submission", "screenshots")
PORT, MODBUS = 8055, 5055
BASE = f"http://127.0.0.1:{PORT}"
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]


def browser() -> str:
    for b in BROWSERS:
        if os.path.isfile(b):
            return b
    sys.exit("no Chrome or Edge found; edit BROWSERS in tools/capture_screenshots.py")


def post(path: str, body: dict) -> dict:
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return json.loads(r.read())


def go(day: int, minute: int, settle: int = 0) -> None:
    """Fast-forward to a day and minute of day, let `settle` more minutes pass at 1 min/s, then pause."""
    post("/sim/speed", {"speed": 1, "paused": False})
    post("/sim/jump", {"day": day, "minute": minute})
    target = (day - 1) * 1440 + minute + settle
    t0 = time.time()
    while time.time() - t0 < 240:
        s = get("/sim/state")
        if s.get("error"):
            sys.exit("simulator error: " + s["error"])
        if not s["jumping"] and s["t"] >= target:
            break
        time.sleep(0.5)
    post("/sim/speed", {"speed": 1, "paused": True})
    s = get("/sim/state")
    print(f"  at day {s['t'] // 1440 + 1} {s['t'] % 1440 // 60:02d}:{s['t'] % 60:02d}")


def shot(exe: str, profile: str, name: str, path: str, w: int, h: int, scale: float = 2.0, budget: int = 6000) -> str:
    out = os.path.join(OUT, name + ".png")
    cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={profile}", f"--window-size={w},{h}", f"--force-device-scale-factor={scale}",
           f"--virtual-time-budget={budget}", f"--screenshot={out}", BASE + path if path.startswith("/") else path]
    subprocess.run(cmd, capture_output=True, timeout=120)
    ok = os.path.isfile(out) and os.path.getsize(out) > 5000
    print(f"  {'ok  ' if ok else 'FAIL'} {name}.png")
    return out


def main() -> None:
    exe = browser()
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):                              # empty it; removing the folder itself fails while OneDrive holds it
        os.remove(os.path.join(OUT, f))
    profile = tempfile.mkdtemp(prefix="kaan-capture-")
    server = subprocess.Popen([sys.executable, "-u", os.path.join(ROOT, "run_demo.py"), "--port", str(PORT), "--modbus-port", str(MODBUS),
                               "--no-browser", "--speed", "1", "--adoption", "0.75"], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                get("/sim/state")
                break
            except OSError:
                time.sleep(0.5)
        post("/sim/speed", {"speed": 1, "paused": True})
        D = (1366, 900)                                    # a laptop
        S = lambda n, p, size=D, **kw: shot(exe, profile, n, p, size[0], size[1], **kw)

        def phone(name: str, path: str, h: int = 844) -> None:
            # the dashboard at a real phone width (390 px), inside the phone frame page
            shot(exe, profile, name, "/phone.html?h=%d&src=%s" % (h, urllib.parse.quote(path, safe="")), 520, h + 90, scale=2.5, budget=8000)

        print("Day 1: the first alert, from physics alone")
        go(1, 8 * 60 + 40)
        S("01_day1_misalignment_alert_no_training_data", "/classic?tab=alerts&strip=min&open=fix", (1366, 1000))
        S("02_day1_motors", "/classic?tab=motors&strip=min", (1366, 1150))

        print("Day 9: the baseline")
        go(9, 12 * 60)
        S("03_baseline_kaan_is_listening", "/classic?tab=today&strip=min", (1366, 1500))

        print("Day 15: the first break after the baseline, nobody acting yet")
        post("/sim/adoption", {"adoption": 0})
        go(15, 10 * 60 + 29, settle=6)
        post("/sim/adoption", {"adoption": 0.75})
        S("04_alerts_motors_left_on_in_a_break", "/classic?tab=alerts&strip=min", (1366, 1500))
        phone("05_phone_alert_english", "/classic?tab=alerts&strip=min")
        phone("06_phone_alert_hindi", "/classic?tab=alerts&strip=min&lang=hi")
        phone("07_phone_alert_tamil_with_fix_card", "/classic?tab=alerts&strip=min&lang=ta&open=fix", 1000)

        print("Day 16: an early bearing fault on cooling pump W1")
        go(16, 15 * 60)
        S("08_early_bearing_wear_alert", "/classic?tab=alerts&strip=min&open=fix", (1366, 1000))
        S("09_motor_W1_health_trend", "/classic?tab=motors&strip=min&asset=W1", (1366, 1700), budget=8000)

        print("Day 26: the owner's view after eleven days of acting on alerts")
        go(26, 11 * 60 + 40)
        S("10_owner_view_today", "/classic?tab=today&strip=min", (1366, 1500))
        phone("11_phone_owner_view", "/classic?tab=today&strip=min", 1000)
        S("12_motors_live", "/classic?tab=motors&strip=min", (1366, 1150))
        S("13_motor_B1_before_and_after_alignment", "/classic?tab=motors&strip=min&asset=B1", (1366, 1700), budget=8000)
        S("14_savings_ledger_and_weekly_report", "/classic?tab=savings&strip=min", (1366, 3400), budget=9000)
        S("15_kit_status_modbus_and_simulations", "/classic?tab=more&strip=min", (1366, 4300), budget=9000)
        S("16_verification_report_for_an_auditor", "/report", (1000, 3500), budget=8000)
        S("17_dashboard_with_simulator_controls", "/classic?tab=today", (1366, 900))
    finally:
        server.terminate()
        shutil.rmtree(profile, ignore_errors=True)

    index = ["KAAN prototype - screenshots", "",
             "Every picture is the real dashboard showing the real gateway's data. The factory behind it is a",
             "simulated 15-motor plant (the dark 'Demo factory' strip says so on every screen).", ""]
    index += [f"  {f}" for f in sorted(os.listdir(OUT)) if f.endswith(".png")]
    with open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(index) + "\n")
    z = os.path.join(ROOT, "submission", "KAAN_prototype_screenshots.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(OUT)):
            zf.write(os.path.join(OUT, f), f)
    print(f"\n{len(index) - 5} screenshots -> {z}  ({os.path.getsize(z) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
