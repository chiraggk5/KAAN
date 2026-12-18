"""Tests for the tools built for the people around the dashboard: the installer, the technician,
the shift supervisor and the owner.   Run:  python -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import os
import sys
import unittest
import urllib.request

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from kaan import qr  # noqa: E402
from kaan.gateway import labels, views  # noqa: E402
from kaan.gateway.api import GatewayServer  # noqa: E402
from kaan.gateway.engine import Engine  # noqa: E402
from kaan.gateway.notify import Notifier, trim  # noqa: E402
from kaan.site import DAY, default_site, panel_channels, site_from_json, site_to_json  # noqa: E402
from kaan.twin.plant import PlantTwin  # noqa: E402
from kaan.twin.runner import DirectLink, Runner  # noqa: E402
from kaan.twin.staff import Staff  # noqa: E402
from kaan.twin.wiring import Wiring  # noqa: E402


def plant(seed=7):
    site = default_site()
    eng = Engine(site)
    tw = PlantTwin(site, seed=seed)
    link = DirectLink(eng)
    w = Wiring(site, seed)
    return site, eng, tw, w, Runner(tw, link, Staff(tw, link, seed=seed), wiring=w)


def codes(item):
    return {f["code"] for f in item["findings"]}


class Installer(unittest.TestCase):
    def test_a_clean_install_has_no_faults(self):
        site, eng, tw, w, r = plant()
        r.run_until(10 * 60)
        rep = eng.comm.report(eng)
        self.assertEqual(rep["tally"]["fail"], 0, rep)
        self.assertTrue(rep["ready"])

    def test_install_mistakes_are_named_with_a_fix(self):
        site, eng, tw, w, r = plant()
        w.reverse("C1")
        w.wrong_phase("P1")
        w.no_voltage.add("PN-C")
        tw.node_for("W1")["loose"] = True
        tw.node_for("C1")["far"] = True
        r.run_until(10 * 60)
        rep = eng.comm.report(eng)
        by = {i["asset_id"]: i for p in rep["panels"] for i in p["inputs"]}
        nodes = {n["asset_id"]: n for n in rep["nodes"]}
        self.assertIn("reversed", codes(by["C1"]))
        self.assertIn("wrong_phase", codes(by["P1"]))
        for a in ("P2", "M1", "G1", "K1", "K2"):
            self.assertIn("no_voltage", codes(by[a]))
        self.assertIn("loose", codes(nodes["W1"]))
        self.assertIn("weak", codes(nodes["C1"]))
        self.assertFalse(rep["ready"])
        # a reversed CT still meters the right energy while it waits to be turned round
        c1 = eng.idx["C1"]
        self.assertAlmostEqual(float(eng.kw[c1]), float(tw._last_row[c1]), places=6)
        # and once the electrician has fixed it, the page clears
        w.reset()
        tw.node_for("W1")["loose"] = tw.node_for("C1")["far"] = False
        r.run_until(12 * 60)
        rep = eng.comm.report(eng)
        self.assertEqual(rep["tally"]["fail"], 0, [(i["asset_id"], codes(i)) for p in rep["panels"] for i in p["inputs"]])

    def test_switch_test_finds_swapped_cables_and_the_fix_is_a_reassignment(self):
        site, eng, tw, w, r = plant()
        w.swap("W1", "W2")
        r.run_until(9 * 60)
        # with the cables swapped, the gateway books W2's energy as W1's
        w1, w2 = eng.idx["W1"], eng.idx["W2"]
        self.assertAlmostEqual(float(eng.kw[w1]), float(tw._last_row[w2]), places=6)
        tw.bump("W1", 3)
        r.run_until(9 * 60 + 2)
        sws = eng.comm.report(eng)["switches"]
        self.assertIn(("W2", "off"), [(s["asset_id"], s["went"]) for s in sws])
        self.assertNotIn("W1", [s["asset_id"] for s in sws])
        eng.comm.swap("W1", "W2", "tester", eng.t)
        r.run_until(9 * 60 + 10)
        self.assertAlmostEqual(float(eng.kw[w1]), float(tw._last_row[w1]), places=6)
        self.assertEqual(panel_channels(site)[("PN-A", 3)], "W1")
        self.assertTrue(eng.comm.notes)

    def test_certificate_needs_no_faults_and_is_fingerprinted(self):
        site, eng, tw, w, r = plant()
        w.reverse("C1")
        r.run_until(10 * 60)
        with self.assertRaises(ValueError):
            eng.comm.sign(eng, "Ravi", "demo")
        w.reset()
        r.run_until(10 * 60 + 10)
        cert = eng.comm.sign(eng, "Ravi", "demo")
        self.assertEqual(len(cert["sha256"]), 64)
        self.assertEqual(len(cert["inputs"]), len(site.assets))

    def test_raw_panel_readings_over_http(self):
        eng = Engine(default_site())
        srv = GatewayServer(eng, host="127.0.0.1", port=0)
        srv.start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"

        def post(path, body):
            req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read())

        try:
            for t in range(600, 606):         # PN-A input 0 is C1; the CT is on backwards: negative W and var
                post("/ingest/energy", {"node": "PN-A", "readings": [
                    {"t": t, "ch": 0, "w": -11000.0, "var": -6800.0, "pf": -0.85, "v": 229.0, "a": 56.0}]})
            c1 = eng.idx["C1"]
            self.assertAlmostEqual(float(eng.kw[c1]), 33.0, places=3)
            rep = json.loads(urllib.request.urlopen(base + "/api/commission", timeout=5).read())
            c1_in = rep["panels"][0]["inputs"][0]
            self.assertEqual(c1_in["asset_id"], "C1")
            self.assertIn("reversed", codes(c1_in))
            self.assertEqual(post("/api/commission/ct", {"asset_id": "C1", "amps": 150, "by": "t"})["ok"], True)
            self.assertEqual(eng.site.assets[c1].ct_amps, 150)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_site_file_wiring_is_validated(self):
        d = site_to_json(default_site())
        d["assets"][1]["channel"] = 0                  # C2 on the same input as C1
        d["assets"][0]["channel"] = 0
        with self.assertRaises(ValueError):
            panel_channels(site_from_json(d))
        d["assets"][1]["channel"] = 9
        with self.assertRaises(ValueError):
            site_from_json(d)


class Technician(unittest.TestCase):
    def test_qr_encoder_matches_published_values(self):
        # ISO 18004 worked example "HELLO WORLD", version 1-M: data and error-correction codewords
        data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr.rs_remainder(data, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])
        self.assertEqual(qr.format_bits(0), 0b101010000010010)      # level M, mask 0
        self.assertEqual(qr.version_bits(7), 0x07C94)
        for n, size in ((10, 21), (30, 29), (100, 41), (213, 57)):
            self.assertEqual(len(qr.encode("x" * n)), size)
        with self.assertRaises(ValueError):
            qr.encode("x" * 214)

    def test_labels_link_every_motor(self):
        site = default_site()
        page = labels.page(site, "http://192.168.4.1:8000")
        self.assertEqual(page.count('class="lab"'), len(site.assets))
        self.assertIn("KAAN-GATEWAY", page)

    def test_late_buffered_energy_is_booked_not_lost(self):
        site = default_site()
        eng = Engine(site)
        A = eng.A
        kw = np.full((1, A), 5.0)
        eng.ingest_energy_block(600, kw, np.full((1, A), 0.8))
        silent = kw.copy()
        silent[0, 0] = np.nan                             # C1's panel node drops off Wi-Fi for a minute
        eng.ingest_energy_block(601, silent, np.full((1, A), 0.8))
        before = float(eng.days[0].kwh[0])
        self.assertTrue(eng.book_late(601, 0, 30.0))        # its buffer arrives later
        self.assertAlmostEqual(float(eng.days[0].kwh[0]) - before, 0.5)
        self.assertFalse(eng.book_late(601, 0, 30.0))       # never twice
        self.assertFalse(eng.book_late(600, 1, 30.0))       # a minute that was not silent
        self.assertEqual(eng.stale_minutes, 2)

    def test_floor_screen_lock_up_list(self):
        site, eng, tw, w, r = plant()
        r.run_until(21 * 60 + 40)
        f = views.floor(eng, "ta")
        self.assertTrue(f["lockup"]["show"])
        self.assertFalse(f["lockup"]["after_close"])
        tw.off_until[eng.idx["W1"]] = 0
        r.run_until(22 * 60 + 5)
        f = views.floor(eng, "en")
        self.assertTrue(f["lockup"]["after_close"])
        on = {site.assets[a].id for a in range(eng.A) if eng.on[a]}
        self.assertEqual({x["id"] for x in f["lockup"]["still_on"]}, on)


class Owner(unittest.TestCase):
    def test_payback_and_weekly_message(self):
        site, eng, tw, w, r = plant()
        r.run_until(3 * DAY)
        p = views.payback(eng)
        self.assertGreater(p["spent_rs"], site.kit_cost_rs)
        self.assertIsNone(p["per_month_rs"])               # still in the baseline
        msg = views.summary(eng, "ta")["text"]
        self.assertIn(site.name, msg)
        self.assertIn("₹", msg)

    def test_text_messages_respect_the_limits(self):
        site = default_site()
        eng = Engine(site)
        eng.ingest_energy_block(600, np.zeros((1, eng.A)), np.zeros((1, eng.A)))
        sent = []

        class Modem:
            name = "test"

            def send(self, phone, text):
                sent.append((phone, text))
                return True, "ok"

        n = Notifier(eng, Modem())
        a = eng.idx["W1"]
        with eng.lock:
            eng._alert("temperature", a, 600, "critical", {"temp": 97.0, "normal": 61.0})
        n.poll()
        want = [r for r in site.recipients if Notifier.wants(r, eng.alerts[-1])]
        self.assertEqual(len(sent), len(want))
        self.assertTrue(all("W1" in t for _, t in sent))
        self.assertTrue(all(len(t) <= 160 for _, t in sent))
        with eng.lock:                                      # the same alert again: held, not re-sent
            eng.alerts[-1]["status"] = "resolved"
            eng._alert("temperature", a, 610, "critical", {"temp": 98.0, "normal": 61.0})
        n.poll()
        self.assertEqual(len(sent), len(want))
        self.assertTrue(any(m["status"] == "held" for m in n.state()["outbox"]))
        self.assertEqual(len(trim("க" * 100)), 70)

    def test_same_kind_alerts_go_out_as_one_message(self):
        site = default_site()
        eng = Engine(site)
        eng.ingest_energy_block(600, np.zeros((1, eng.A)), np.zeros((1, eng.A)))
        sent = []

        class Modem:
            name = "test"

            def send(self, phone, text):
                sent.append((phone, text))
                return True, "ok"

        n = Notifier(eng, Modem())
        with eng.lock:
            for aid in ("W1", "B1"):
                eng._alert("temperature", eng.idx[aid], 600, "critical", {"temp": 97.0, "normal": 61.0})
        n.poll()
        want = [r for r in site.recipients if Notifier.wants(r, eng.alerts[-1])]
        self.assertEqual(len(sent), len(want))                  # one each, not two each
        self.assertTrue(all("W1, B1" in t for _, t in sent))


if __name__ == "__main__":
    unittest.main()
