"""Tests for the KAAN prototype.   Run:  python -m unittest discover -s tests -v"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from kaan import bearing, dsp, packet, signals  # noqa: E402
from kaan.gateway import views  # noqa: E402
from kaan.gateway.api import GatewayServer  # noqa: E402
from kaan.gateway.engine import ENV_RATIO_ALERT, Engine  # noqa: E402
from kaan.gateway.i18n import render, rupees  # noqa: E402
from kaan.gateway.ledger import Ledger  # noqa: E402
from kaan.gateway.modbus import ModbusServer, read_registers  # noqa: E402
from kaan.site import DAY, default_site, load_site, site_from_json, site_to_json  # noqa: E402
from kaan.twin.plant import PlantTwin  # noqa: E402
from kaan.twin.runner import DirectLink, Runner  # noqa: E402
from kaan.twin.staff import Staff  # noqa: E402


def site_without_baseline():
    s = default_site()
    s.baseline_days = 0
    return s


def feed(eng, t0, t1, kw_by_asset):
    """Feed minutes t0..t1-1 with the given constant kW per asset id (others off)."""
    row = np.zeros(eng.A)
    for k, v in kw_by_asset.items():
        row[eng.idx[k]] = v
    eng.ingest_energy_block(t0, np.tile(row, (t1 - t0, 1)))


class Physics(unittest.TestCase):
    def test_bearing_frequencies(self):
        o = bearing.orders_for("6205")
        self.assertAlmostEqual(o["bpfo"] * 1480 / 60, 88.4, delta=0.1)
        self.assertAlmostEqual(o["bpfo"] + o["bpfi"], 9.0, places=6)       # sums to the number of balls

    def test_iso_zones(self):
        self.assertEqual(bearing.iso_zone(1.0, 37), "A")
        self.assertEqual(bearing.iso_zone(2.0, 37), "B")
        self.assertEqual(bearing.iso_zone(3.6, 15), "C")
        self.assertEqual(bearing.iso_zone(5.0, 37), "D")
        self.assertEqual(bearing.zone_standard(11), "ISO 10816-1 Class I")

    def test_envelope_rule_sees_an_early_fault_that_velocity_misses(self):
        o = bearing.orders_for("6205")
        cfg = dsp.NodeConfig(shaft_hz=1480 / 60, orders=o)
        out = {}
        for name, amp in (("healthy", 0.0), ("fault", 0.1)):
            rng = np.random.default_rng(5)
            x = signals.synth(rng, 26667.0, 53760 / 26667.0, signals.MachineVib(bearing_amp_g=amp))
            y, fs = signals.sense(rng, x, 26667.0, "IIS3DWB")
            out[name] = dsp.extract_features(y, fs, cfg)
        self.assertLess(out["healthy"]["bpfo"], ENV_RATIO_ALERT)
        self.assertGreater(out["fault"]["bpfo"], 2 * ENV_RATIO_ALERT)
        self.assertAlmostEqual(out["fault"]["vel_rms"], out["healthy"]["vel_rms"], delta=0.1)
        self.assertEqual(bearing.iso_zone(out["fault"]["vel_rms"], 37), "A")


class Packet(unittest.TestCase):
    def test_round_trip_and_size(self):
        feat = {"vel_rms": 1.234, "bpfo": 7.4, "acc_rms": 0.0398, "shaft_hz": 24.71, "hf_rms": 0.0211}
        raw = packet.encode(103, 21000, 9, 3590, 48.37, feat)
        self.assertEqual(len(raw), 45)
        self.assertLessEqual(len(raw), 51)                                  # IN865 payload cap
        p = packet.decode(raw)
        self.assertEqual((p["node_id"], p["t_min"], p["seq"]), (103, 21000, 9))
        self.assertAlmostEqual(p["vel_rms"], 1.234, places=3)
        self.assertAlmostEqual(p["temp_c"], 48.37, places=2)

    def test_corruption_is_rejected(self):
        raw = bytearray(packet.encode(101, 1, 1, 3600, 30.0, {"vel_rms": 1.0}))
        raw[14] ^= 0x01
        with self.assertRaises(ValueError):
            packet.decode(bytes(raw))


class LedgerChain(unittest.TestCase):
    def test_tampering_breaks_the_chain(self):
        led = Ledger(0.710)
        for i in range(5):
            led.append(asset_id="M1", cause="break_idle", alert_id=i + 1, t_start=100 * i, t_end=100 * i + 10, kw_metered=6.0,
                       minutes=10, kwh_saved=1.0, rupees_saved=8.0, method="test", evidence={"ack_by": "x"})
        self.assertTrue(led.verify()["ok"])
        self.assertAlmostEqual(led.totals()["t_co2"], 5 * 0.710 / 1000)
        led.rows[2]["kwh_saved"] = 99.0
        v = led.verify()
        self.assertFalse(v["ok"])
        self.assertEqual(v["first_bad"], 3)


class IdleRule(unittest.TestCase):
    """Monday of the demo site: production from 06:00, a break 08:00-08:15."""

    def setUp(self):
        self.eng = Engine(site_without_baseline())
        feed(self.eng, 470, 480, {"M1": 14.0})          # producing

    def alert(self):
        return next(a for a in self.eng.alerts if a["kind"] == "break_idle")

    def test_three_readings_in_a_row_then_an_alert(self):
        feed(self.eng, 480, 482, {"M1": 6.0})
        self.assertEqual(len(self.eng.alerts), 0)
        feed(self.eng, 482, 483, {"M1": 6.0})
        al = self.alert()
        self.assertEqual((al["asset_id"], al["t_raised"], al["expected_end"]), ("M1", 482, 495))
        text = render(al, "Sand mixer M1", "ta")
        self.assertIn("08:15", text["body"])

    def test_two_keys_ack_and_meter_give_a_credit(self):
        feed(self.eng, 480, 486, {"M1": 6.0})
        self.eng.ack_alert(self.alert()["id"], "supervisor")
        feed(self.eng, 486, 500, {})                    # the meter sees it stop at 08:06
        self.assertEqual(self.alert()["status"], "acted")
        row = self.eng.ledger.rows[0]
        self.assertEqual(row["minutes"], 9)             # 08:06 -> 08:15
        self.assertAlmostEqual(row["kwh_saved"], 6.0 * 9 / 60, places=3)
        self.assertEqual(row["evidence"]["ack_by"], "supervisor")
        self.assertTrue(self.eng.ledger.verify()["ok"])

    def test_no_ack_means_no_credit(self):
        feed(self.eng, 480, 486, {"M1": 6.0})
        feed(self.eng, 486, 520, {})
        self.assertEqual(self.alert()["status"], "unconfirmed")
        self.assertEqual(len(self.eng.ledger.rows), 0)

    def test_left_on_through_the_break_is_a_miss(self):
        feed(self.eng, 480, 495, {"M1": 6.0})
        feed(self.eng, 495, 500, {"M1": 14.0})
        self.assertEqual(self.alert()["status"], "missed")
        self.assertEqual(len(self.eng.ledger.rows), 0)

    def test_overnight_credit_stops_at_the_next_morning_even_before_a_holiday(self):
        sat_2200 = 5 * DAY + 22 * 60                    # Saturday night; Sunday is closed
        feed(self.eng, 500, sat_2200, {})
        feed(self.eng, sat_2200, sat_2200 + 10, {"W1": 11.0})
        al = next(a for a in self.eng.alerts if a["kind"] == "overnight")
        self.assertEqual(al["expected_end"], 6 * DAY + 6 * 60)             # Sunday 06:00, not Monday


class Integration(unittest.TestCase):
    def test_modbus_is_readable_and_read_only(self):
        eng = Engine(site_without_baseline())
        feed(eng, 470, 480, {"C1": 38.0, "M1": 14.0})
        srv = ModbusServer(eng, host="127.0.0.1", port=0)
        srv.start()
        port = srv.server_address[1]
        try:
            site = read_registers("127.0.0.1", port, 0, 16)
            self.assertEqual(site[0], 0x4B41)
            self.assertEqual(site[2], 15)
            self.assertEqual((site[6] << 16) | site[7], 5200)              # 52.00 kW
            c1 = read_registers("127.0.0.1", port, 100, 17, fc=4)
            self.assertEqual((c1[0], c1[1], c1[16]), (2, 3800, 370))
            with self.assertRaises(IOError):
                read_registers("127.0.0.1", port, 0, 1, fc=6)              # write single register
            with self.assertRaises(IOError):
                read_registers("127.0.0.1", port, 5000, 10)                # outside the map
        finally:
            srv.shutdown()
            srv.server_close()

    def test_http_ingest_like_real_nodes(self):
        eng = Engine(site_without_baseline())
        srv = GatewayServer(eng, host="127.0.0.1", port=0)
        srv.start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"

        def post(path, body):
            req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read())

        try:
            for t in range(470, 480):                                       # six 10-second readings per minute
                post("/ingest/energy", {"readings": [{"t": t, "asset_id": "M1", "kw": 14.0, "pf": 0.85}] * 6})
            for t in range(480, 487):
                post("/ingest/energy", {"readings": [{"t": t, "asset_id": "M1", "kw": 6.0, "pf": 0.45}] * 6})
            ov = json.loads(urllib.request.urlopen(base + "/api/overview?lang=hi", timeout=5).read())
            self.assertEqual(ov["kpi"]["open_alerts"], 1)
            al = json.loads(urllib.request.urlopen(base + "/api/alerts?lang=hi", timeout=5).read())["open"][0]
            self.assertIn("Sand mixer M1", al["title"])
            self.assertEqual(post("/api/ack", {"id": al["id"], "by": "tester"})["ok"], True)
            raw = packet.encode(101, 485, 1, 3600, 41.0, {"vel_rms": 0.9, "vel_1x": 0.7, "vel_2x": 0.3, "acc_rms": 0.03,
                                                         "kurtosis": 3.0, "hf_rms": 0.02, "bpfo": 2.0, "bpfi": 2.1, "bsf": 1.9})
            self.assertEqual(post("/ingest/health", {"packet": base64.b64encode(raw).decode()})["zone"], "A")
            self.assertEqual(post("/ingest/health", {"packet": raw.hex()})["ok"], True)
            bad = bytearray(raw)
            bad[20] ^= 0xFF
            with self.assertRaises(urllib.error.HTTPError):
                post("/ingest/health", {"packet": bytes(bad).hex()})
            self.assertIn("kaan", urllib.request.urlopen(base + "/", timeout=5).read().decode().lower())
        finally:
            srv.shutdown()
            srv.server_close()

    def test_web_app_is_served_and_old_links_still_work(self):
        eng = Engine(site_without_baseline())
        srv = GatewayServer(eng, host="127.0.0.1", port=0)
        srv.start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        try:
            home = urllib.request.urlopen(base + "/", timeout=5).read().decode()
            for script in ("core.js", "pages.js", "install.js", "boot.js"):           # every script the app shell loads
                self.assertIn(f"/app/{script}", home)
                with urllib.request.urlopen(f"{base}/app/{script}", timeout=5) as r:
                    self.assertIn("javascript", r.headers["Content-Type"])
            with urllib.request.urlopen(base + "/app/app.css", timeout=5) as r:
                self.assertIn("text/css", r.headers["Content-Type"])
            classic = urllib.request.urlopen(base + "/classic", timeout=5).read().decode()
            self.assertIn("app.js", classic)                                         # the first dashboard, kept for the Phase 2 screenshots
            with self.assertRaises(urllib.error.HTTPError) as cm:                    # QR labels print /m/<id>
                urllib.request.build_opener(NoRedirect).open(base + "/m/M1", timeout=5)
            self.assertEqual(cm.exception.code, 302)
            self.assertEqual(cm.exception.headers["Location"], "/#/motors/M1")
        finally:
            srv.shutdown()
            srv.server_close()


class EndToEnd(unittest.TestCase):
    @staticmethod
    def run_factory(adoption):
        site = default_site()
        site.baseline_days = 7                           # a short baseline keeps the test quick
        eng = Engine(site)
        tw = PlantTwin(site, seed=42, health=False)
        link = DirectLink(eng)
        Runner(tw, link, Staff(tw, link, adoption=adoption, seed=42)).run_until(15 * DAY)
        true = sum(tw.cf_by_day[d] - tw.kwh_by_day[d] for d in range(7, 14))
        return eng, tw, true, eng.ledger.totals(7 * DAY, 14 * DAY)["kwh"]

    def test_ledger_tracks_the_true_saving(self):
        eng, tw, true, led = self.run_factory(1.0)
        self.assertGreater(true, 300)
        self.assertLess(abs(led - true) / true, 0.15)
        self.assertTrue(eng.ledger.verify()["ok"])
        untouched = PlantTwin(default_site(), seed=42, health=False)       # same factory, nobody acting
        untouched.step(15 * DAY)
        self.assertAlmostEqual(sum(tw.units_by_day.values()), sum(untouched.units_by_day.values()), places=6)   # throughput is never touched
        wk = views.weekly(eng, 2)
        self.assertLess(wk["sec_verified_index"], 100)

    def test_nobody_acts_nothing_is_credited(self):
        eng, tw, true, led = self.run_factory(0.0)
        self.assertLess(abs(true), 1.0)
        self.assertEqual(led, 0.0)
        self.assertGreater(sum(a["status"] == "missed" for a in eng.alerts), 50)

    def test_rupee_grouping(self):
        self.assertEqual(rupees(129600), "1,29,600")
        self.assertEqual(rupees(5760000), "57,60,000")
        self.assertEqual(rupees(950), "950")


class Hardening(unittest.TestCase):
    def test_a_silent_meter_is_not_a_switch_off(self):
        eng = Engine(site_without_baseline())
        feed(eng, 470, 480, {"M1": 14.0})
        feed(eng, 480, 486, {"M1": 6.0})
        al = next(a for a in eng.alerts if a["kind"] == "break_idle")
        eng.ack_alert(al["id"], "supervisor")
        rows = np.zeros((9, eng.A))
        rows[:, eng.idx["M1"]] = np.nan                  # the panel node drops off the network at 08:06
        eng.ingest_energy_block(486, rows)
        self.assertEqual(len(eng.ledger.rows), 0)        # no reading is not a reading of zero
        panel = next(p for p in views.kit(eng)["panels"] if "M1" in p["motors"])
        self.assertIn("M1", panel["silent"])
        feed(eng, 495, 500, {"M1": 14.0})
        self.assertEqual(al["status"], "missed")
        self.assertEqual(len(eng.ledger.rows), 0)

    def test_restart_resumes_exactly(self):
        def build():
            site = default_site()
            site.baseline_days = 3
            eng = Engine(site)
            tw = PlantTwin(site, seed=11, health=False)
            link = DirectLink(eng)
            return eng, link, Runner(tw, link, Staff(tw, link, adoption=1.0, seed=11))

        straight, _, r1 = build()
        r1.run_until(8 * DAY)
        before, link, r2 = build()
        r2.run_until(5 * DAY + 137)                      # stop mid-morning with episodes and alerts open
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "kaan.state")
            before.save_state(path)
            resumed = Engine.load_state(path)
        link.engine = resumed                            # the old gateway process is gone
        r2.run_until(8 * DAY)
        self.assertGreater(len(straight.ledger.rows), 50)
        self.assertEqual([r["hash"] for r in resumed.ledger.rows], [r["hash"] for r in straight.ledger.rows])
        self.assertEqual([(a["kind"], a["status"]) for a in resumed.alerts], [(a["kind"], a["status"]) for a in straight.alerts])
        self.assertTrue(resumed.ledger.verify()["ok"])

    def test_site_file(self):
        ref = default_site()
        site = load_site(os.path.join(ROOT, "config", "site.example.json"))
        self.assertEqual(site_to_json(site, True), site_to_json(ref, True))
        self.assertTrue((site.week_mode == ref.week_mode).all())
        bad = site_to_json(ref)
        bad["assets"][0]["kind"] = "turbine"
        with self.assertRaises(ValueError):
            site_from_json(bad)
        late = site_to_json(ref)
        late["epoch"] = "2026-12-09"                     # a Wednesday
        with self.assertRaises(ValueError):
            site_from_json(late)


class Audit(unittest.TestCase):
    """A factory with a leak repair, checked the way an auditor would check it."""

    @classmethod
    def setUpClass(cls):
        site = default_site()
        site.baseline_days = 7
        cls.eng = Engine(site)
        tw = PlantTwin(site, seed=5, health=False)
        link = DirectLink(cls.eng)
        Runner(tw, link, Staff(tw, link, adoption=1.0, leak_target=0.18, seed=5)).run_until(16 * DAY)

    def test_report_agrees_with_the_ledger(self):
        rep = views.mv_report(self.eng)
        self.assertTrue(rep["chain"]["ok"])
        self.assertAlmostEqual(rep["result"]["saved_kwh"], self.eng.ledger.totals()["kwh"], delta=0.06)
        self.assertIn("leak_repair", [c["cause"] for c in rep["causes"]])
        self.assertEqual(sum(p["rows"] for p in rep["people"]), len(self.eng.ledger.rows))

    def test_offline_verifier_accepts_the_ledger_and_catches_tampering(self):
        tool = os.path.join(ROOT, "tools", "verify_ledger.py")
        head = self.eng.ledger.verify()["head"]
        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, "ledger.csv")
            with open(good, "w", newline="", encoding="utf-8") as fh:
                fh.write(views.ledger_csv(self.eng))
            r = subprocess.run([sys.executable, tool, good, head], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("chain intact", r.stdout)
            def save(path, rows):
                with open(path, "w", newline="", encoding="utf-8") as out:
                    out.write("\n".join(rows) + "\n")

            with open(good, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            # 1. somebody inflates one saving
            cells = lines[40].split(",")
            cells[8] = str(float(cells[8]) + 50.0)
            edited = os.path.join(tmp, "edited.csv")
            save(edited, lines[:40] + [",".join(cells)] + lines[41:])
            self.assertEqual(subprocess.run([sys.executable, tool, edited], capture_output=True, text=True).returncode, 1)
            # 2. somebody drops the last rows: the chain still links, but the head hash gives it away
            short = os.path.join(tmp, "short.csv")
            save(short, lines[:-3])
            self.assertEqual(subprocess.run([sys.executable, tool, short], capture_output=True, text=True).returncode, 0)
            self.assertEqual(subprocess.run([sys.executable, tool, short, head], capture_output=True, text=True).returncode, 1)


@unittest.skipUnless(shutil.which("gcc"), "gcc not on the PATH")
class Firmware(unittest.TestCase):
    def test_c_port_matches_the_python_reference(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "firmware", "host_test", "run_host_test.py")],
                           capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])

    @unittest.skipUnless(shutil.which("g++"), "g++ not on the PATH")
    def test_sketches_parse_against_stub_headers(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "firmware", "host_test", "check_sketches.py")],
                           capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
