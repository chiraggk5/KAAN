"""Simulation B - can the per-event ledger prove a saving that a bill cannot?

40 simulated 15-motor factories (different random habits and order books), each
run for a 14-day baseline and then 28 days with KAAN, in two cases:
  conservative  40 % of "switch it off" alerts acted on, leak load 30 % -> 25 %
  moderate      75 % acted on, leak load 30 % -> 18 %
plus one misaligned blower corrected at the first Sunday after the baseline.

The gateway in the loop is the real one (kaan.gateway.engine) - the same rules
and the same ledger the dashboard shows. Ground truth comes from the twin's
counterfactual: the same factory, same random draws, with no KAAN.

Three ways of measuring the saving are compared against that truth:
  * KAAN's per-event ledger
  * whole-plant before/after, energy per unit (kWh per unit, baseline vs after)
  * whole-plant before/after, raw kWh per day

Run:  python -m sims.sim_b_factories
Synthetic factories built on stated assumptions - not field data.
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from kaan.gateway.engine import Engine
from kaan.site import DAY, default_site
from kaan.twin.plant import PlantTwin
from kaan.twin.runner import DirectLink, Runner
from kaan.twin.staff import Staff
from sims import svgplot

N_FACTORIES = 40
BASE_DAYS, KAAN_DAYS = 14, 28
CASES = {"conservative": {"adoption": 0.40, "leak_target": 0.25},
         "moderate": {"adoption": 0.75, "leak_target": 0.18},
         "control": {"adoption": 0.0, "leak_target": None}}       # nobody acts: the ledger must stay empty
OUT = os.path.join(os.path.dirname(__file__), "results")


def run_factory(args) -> dict:
    seed, case = args
    cfg = CASES[case]
    site = default_site()
    eng = Engine(site, db=None)
    tw = PlantTwin(site, seed=seed, health=False)
    link = DirectLink(eng)
    staff = Staff(tw, link, adoption=cfg["adoption"], leak_target=cfg["leak_target"], seed=seed)
    r = Runner(tw, link, staff)
    fix_t = (BASE_DAYS + 6) * DAY + 10 * 60            # first Sunday after the baseline, 10:00
    r.run_until(fix_t)
    if case != "control":
        tw.fix_alignment("B1")
        eng.mark_measure("misalignment", "B1", by="maintenance")
    r.run_until((BASE_DAYS + KAAN_DAYS + 1) * DAY)     # one extra day so the last day is settled
    pre = range(BASE_DAYS)
    post = range(BASE_DAYS, BASE_DAYS + KAAN_DAYS)
    kwh_pre = sum(tw.kwh_by_day[d] for d in pre)
    u_pre = sum(tw.units_by_day[d] for d in pre)
    kwh_post = sum(tw.kwh_by_day[d] for d in post)
    cf_post = sum(tw.cf_by_day[d] for d in post)
    u_post = sum(tw.units_by_day[d] for d in post)
    true = cf_post - kwh_post
    t0, t1 = BASE_DAYS * DAY, (BASE_DAYS + KAAN_DAYS) * DAY
    ledger = eng.ledger.totals(t0, t1)["kwh"]
    sec_est = (1.0 - (kwh_post / u_post) / (kwh_pre / u_pre)) * (kwh_pre / u_pre) * u_post
    raw_est = (kwh_pre / BASE_DAYS - kwh_post / KAAN_DAYS) * KAAN_DAYS
    by_cause: dict[str, float] = {}
    for row in eng.ledger.rows:
        if t0 <= row["t_start"] < t1:
            by_cause[row["cause"]] = by_cause.get(row["cause"], 0.0) + row["kwh_saved"]
    idle_alerts = [a for a in eng.alerts if a["kind"] in ("break_idle", "after_shift", "overnight")]
    return {
        "seed": seed, "case": case, "true_kwh": true, "true_pct": 100 * true / cf_post, "ledger_kwh": ledger,
        "sec_est_kwh": sec_est, "raw_est_kwh": raw_est, "cf_post_kwh": cf_post,
        "baseline_mwh_year": sum(tw.cf_by_day[d] for d in pre) / BASE_DAYS * 365 / 1000,
        "comp_share": 100 * sum(tw.comp_cf_by_day[d] for d in pre) / sum(tw.cf_by_day[d] for d in pre),
        "nonprod_share": 100 * sum(tw.nonprod_cf_by_day[d] for d in pre) / sum(tw.cf_by_day[d] for d in pre),
        "units_ratio": u_post / (KAAN_DAYS / BASE_DAYS * u_pre), "by_cause": by_cause,
        "alerts": len(idle_alerts), "acted": sum(a["status"] == "acted" for a in idle_alerts),
        "chain_ok": eng.ledger.verify()["ok"],
    }


def summarise(rows: list[dict]) -> dict:
    out = {"n_factories": N_FACTORIES, "baseline_days": BASE_DAYS, "kaan_days": KAAN_DAYS, "cases": {}}
    base = [r for r in rows if r["case"] == "conservative"]
    out["plant"] = {"baseline_mwh_year_median": float(np.median([r["baseline_mwh_year"] for r in base])),
                    "baseline_mwh_year_range": [float(min(r["baseline_mwh_year"] for r in base)),
                                                float(max(r["baseline_mwh_year"] for r in base))],
                    "compressor_share_pct": float(np.median([r["comp_share"] for r in base])),
                    "nonproductive_share_pct": float(np.median([r["nonprod_share"] for r in base]))}
    for case in CASES:
        rs = [r for r in rows if r["case"] == case]
        if case == "control":
            out["cases"][case] = {"true_kwh_max": float(max(abs(r["true_kwh"]) for r in rs)),
                                  "ledger_kwh_max": float(max(r["ledger_kwh"] for r in rs)),
                                  "alerts_median": float(np.median([r["alerts"] for r in rs]))}
            continue
        tp = np.array([r["true_pct"] for r in rs])
        tk = np.array([r["true_kwh"] for r in rs])
        err = lambda key: 100 * np.abs(np.array([r[key] for r in rs]) - tk) / tk
        e_led, e_sec, e_raw = err("ledger_kwh"), err("sec_est_kwh"), err("raw_est_kwh")
        signed = 100 * (np.array([r["ledger_kwh"] for r in rs]) - tk) / tk
        sec_pct = 100 * np.array([r["sec_est_kwh"] for r in rs]) / np.array([r["cf_post_kwh"] for r in rs])
        causes: dict[str, float] = {}
        for r in rs:
            for k, v in r["by_cause"].items():
                causes[k] = causes.get(k, 0.0) + v / len(rs)
        out["cases"][case] = {
            "energy_per_unit_fall_pct": {"median": float(np.median(tp)), "p5": float(np.quantile(tp, 0.05)),
                                         "p95": float(np.quantile(tp, 0.95))},
            "true_kwh_median_4wk": float(np.median(tk)),
            "ledger_error_pct": {"median": float(np.median(e_led)), "p90": float(np.quantile(e_led, 0.9)),
                                 "signed_median": float(np.median(signed))},
            "before_after_sec_error_pct": {"median": float(np.median(e_sec)), "p90": float(np.quantile(e_sec, 0.9))},
            "before_after_raw_error_pct": {"median": float(np.median(e_raw)), "p90": float(np.quantile(e_raw, 0.9))},
            "before_after_sec_reported_pct_range": [float(np.quantile(sec_pct, 0.05)), float(np.quantile(sec_pct, 0.95))],
            "alerts_median": float(np.median([r["alerts"] for r in rs])),
            "acted_share": float(np.mean([r["acted"] / max(r["alerts"], 1) for r in rs])),
            "ledger_kwh_by_cause_mean": {k: round(v, 1) for k, v in sorted(causes.items(), key=lambda kv: -kv[1])},
            "throughput_ratio_median": float(np.median([r["units_ratio"] for r in rs])),
            "chains_ok": bool(all(r["chain_ok"] for r in rs)),
        }
    return out


def report(s: dict) -> str:
    p = s["plant"]
    L = [f"Simulation B - {s['n_factories']} simulated 15-motor factories, {s['baseline_days']}-day baseline + "
         f"{s['kaan_days']} days with KAAN, real gateway code in the loop",
         f"Plant twin: baseline {p['baseline_mwh_year_median']:.0f} MWh/yr (range {p['baseline_mwh_year_range'][0]:.0f}-"
         f"{p['baseline_mwh_year_range'][1]:.0f}), compressors {p['compressor_share_pct']:.1f} % of energy, "
         f"non-productive running {p['nonproductive_share_pct']:.1f} %", ""]
    for case in ("conservative", "moderate"):
        c = s["cases"][case]
        e = c["energy_per_unit_fall_pct"]
        L += [f"{case.upper()}  ({100 * CASES[case]['adoption']:.0f} % of alerts acted on)",
              f"  energy per unit fell {e['median']:.1f} %  (5-95 %: {e['p5']:.1f}-{e['p95']:.1f} %), throughput unchanged by design",
              f"  how far off each method was (90th percentile across factories; median in brackets):",
              f"    KAAN per-event ledger          {c['ledger_error_pct']['p90']:6.1f} %  ({c['ledger_error_pct']['median']:.1f} %)   "
              f"signed median {c['ledger_error_pct']['signed_median']:+.1f} %",
              f"    before/after, kWh per unit     {c['before_after_sec_error_pct']['p90']:6.1f} %  ({c['before_after_sec_error_pct']['median']:.1f} %)",
              f"    before/after, raw kWh per day  {c['before_after_raw_error_pct']['p90']:6.1f} %  ({c['before_after_raw_error_pct']['median']:.1f} %)",
              f"  a before/after on kWh per unit would have reported anything from "
              f"{c['before_after_sec_reported_pct_range'][0]:+.1f} % to {c['before_after_sec_reported_pct_range'][1]:+.1f} % (5-95 %)",
              f"  ledger kWh by cause (mean per factory, 4 weeks): {c['ledger_kwh_by_cause_mean']}",
              f"  alerts per factory (median) {c['alerts_median']:.0f}, credited {100 * c['acted_share']:.0f} %; "
              f"all ledger hash chains valid: {c['chains_ok']}", ""]
    k = s["cases"]["control"]
    L.append(f"CONTROL (nobody acts): true saving {k['true_kwh_max']:.1f} kWh, ledger credited {k['ledger_kwh_max']:.1f} kWh "
             f"- no acknowledgement, no credit.")
    L.append(f"(ran in {s.get('seconds', 0)} s)")
    return "\n".join(L)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    jobs = [(1000 + i, case) for case in CASES for i in range(N_FACTORIES)]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as ex:
        rows = list(ex.map(run_factory, jobs, chunksize=2))
    s = summarise(rows)
    s["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(OUT, "sim_b.json"), "w", encoding="utf-8") as fh:
        json.dump({"summary": s, "factories": rows}, fh, indent=2)
    groups = []
    for case in ("conservative", "moderate"):
        c = s["cases"][case]
        groups.append({"label": f"{case} - {100 * CASES[case]['adoption']:.0f} % of alerts acted on", "bars": [
            {"name": "Whole-plant before / after (kWh per unit)", "value": c["before_after_sec_error_pct"]["p90"], "color": svgplot.AMBER},
            {"name": "KAAN per-event ledger", "value": c["ledger_error_pct"]["p90"], "color": svgplot.GREEN}]})
    svgplot.bar_chart(os.path.join(OUT, "sim_b.svg"), "Simulation B - how far off each method's measured saving was",
                      groups, "% off the true saving (90th percentile, lower is better)",
                      note=f"{N_FACTORIES} synthetic factories on stated assumptions - not field data. Truth = same factory, same random draws, no KAAN.")
    text = report(s)
    with open(os.path.join(OUT, "sim_b.txt"), "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
