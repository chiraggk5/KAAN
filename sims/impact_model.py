"""The impact model, with every assumption in one place.

One reference site: 15 motors, 150 kW average x 16 h x 300 days = 720 MWh a
year of motor-system energy, Rs 8/kWh all-in, CEA grid factor 0.710 tCO2/MWh.
Run:  python -m sims.impact_model
"""
from __future__ import annotations

import json
import os
import sys

ASSUME = {
    "avg_kw": 150.0, "hours_per_day": 16.0, "days_per_year": 300.0,
    "rs_per_kwh": 8.00, "tco2_per_mwh": 0.710,
    # share of site energy saved by each lever: (conservative, moderate)
    "idle_and_after_hours": (0.010, 0.030),
    "compressed_air_share_of_load": 0.20, "compressed_air_cut": (0.05, 0.10),
    "early_fault_correction": (0.0025, 0.0050),
    "peak_kwh_shifted": (0.01, 0.05), "peak_surcharge_rs": 1.875,      # TN HT: +25 % on Rs 7.50
    "maintenance_baseline_rs": 500000.0, "maintenance_cut": (0.10, 0.20),
    "motors": 15, "subscription_rs_per_motor_month": 300.0,
    "kit_one_time_rs": (60000.0, 100000.0), "kit_life_years": 5,
    "vfd_share_of_load": 0.10, "vfd_saving": 0.30,
}


def model(a: dict = ASSUME) -> dict:
    mwh = a["avg_kw"] * a["hours_per_day"] * a["days_per_year"] / 1000.0
    out = {"reference_mwh": mwh, "reference_rs": mwh * 1000 * a["rs_per_kwh"], "reference_tco2": mwh * a["tco2_per_mwh"], "cases": {}}
    for i, case in enumerate(("conservative", "moderate")):
        cut = (a["idle_and_after_hours"][i] + a["compressed_air_share_of_load"] * a["compressed_air_cut"][i]
               + a["early_fault_correction"][i])
        saved = mwh * cut
        energy_rs = saved * 1000 * a["rs_per_kwh"]
        peak_rs = mwh * 1000 * a["peak_kwh_shifted"][i] * a["peak_surcharge_rs"]
        maint_rs = a["maintenance_baseline_rs"] * a["maintenance_cut"][i]
        sub = a["motors"] * a["subscription_rs_per_motor_month"] * 12
        gross = energy_rs + peak_rs + maint_rs
        net = gross - sub
        lo, hi = a["kit_one_time_rs"]
        out["cases"][case] = {
            "sec_cut_pct": 100 * cut, "mwh_saved": saved, "tco2": saved * a["tco2_per_mwh"],
            "energy_rs": energy_rs, "peak_rs": peak_rs, "maintenance_rs": maint_rs, "gross_rs": gross,
            "subscription_rs": sub, "net_rs": net, "payback_months": [lo / net * 12, hi / net * 12],
            "year1_rs": [net - hi, net - lo], "at_100_sites_mwh": saved * 100, "at_100_sites_tco2": saved * a["tco2_per_mwh"] * 100}
    vfd = mwh * a["vfd_share_of_load"] * a["vfd_saving"]
    out["vfd_upside"] = {"mwh": vfd, "rs": vfd * 1000 * a["rs_per_kwh"], "tco2": vfd * a["tco2_per_mwh"]}
    lo, hi = a["kit_one_time_rs"]
    sub_yr = a["subscription_rs_per_motor_month"] * 12
    out["per_motor_year_rs"] = [lo / a["motors"] / a["kit_life_years"] + sub_yr, hi / a["motors"] / a["kit_life_years"] + sub_yr]
    return out


def _inr(v: float) -> str:
    from kaan.gateway.i18n import rupees
    return "Rs " + rupees(v)


def report(m: dict) -> str:
    c, d = m["cases"]["conservative"], m["cases"]["moderate"]
    row = lambda name, f: f"  {name:<44}{f(c):>16}{f(d):>16}"
    L = [f"Reference site: {m['reference_mwh']:.0f} MWh a year ({_inr(m['reference_rs'])}, {m['reference_tco2']:.0f} tCO2)", "",
         f"  {'':<44}{'conservative':>16}{'moderate':>16}",
         row("Energy per unit cut", lambda x: f"{x['sec_cut_pct']:.2f} %"),
         row("Energy saved, MWh a year", lambda x: f"{x['mwh_saved']:.1f}"),
         row("CO2 avoided, t a year", lambda x: f"{x['tco2']:.1f}"),
         row("Energy saved x Rs 8/kWh", lambda x: _inr(x["energy_rs"])),
         row("Peak-tariff avoidance", lambda x: _inr(x["peak_rs"])),
         row("Maintenance", lambda x: _inr(x["maintenance_rs"])),
         row("Gross benefit", lambda x: _inr(x["gross_rs"])),
         row("Subscription", lambda x: "-" + _inr(x["subscription_rs"])),
         row("Net benefit, every year", lambda x: _inr(x["net_rs"])),
         row("Months to earn back the kit", lambda x: f"{x['payback_months'][0]:.1f}-{x['payback_months'][1]:.1f}"),
         row("Year 1 after the kit, low (Rs 1.0 lakh kit)", lambda x: _inr(x["year1_rs"][0])),
         row("Year 1 after the kit, high (Rs 0.6 lakh kit)", lambda x: _inr(x["year1_rs"][1])),
         row("At 100 factories, MWh a year", lambda x: f"{x['at_100_sites_mwh']:,.0f}"),
         row("At 100 factories, tCO2 a year", lambda x: f"{x['at_100_sites_tco2']:,.0f}"), "",
         f"Not counted (needs capital): drives on throttled pumps and fans, {m['vfd_upside']['mwh']:.1f} MWh, "
         f"{_inr(m['vfd_upside']['rs'])}, {m['vfd_upside']['tco2']:.1f} tCO2 a year",
         f"KAAN cost per motor-year: {_inr(m['per_motor_year_rs'][0])} to {_inr(m['per_motor_year_rs'][1])}"]
    f = os.path.join(os.path.dirname(__file__), "results", "sim_b.json")
    if os.path.isfile(f):
        with open(f, encoding="utf-8") as fh:
            b = json.load(fh)["summary"]["cases"]
        L += ["", f"Cross-check against the plant twin (simulation B): energy per unit fell "
                  f"{b['conservative']['energy_per_unit_fall_pct']['median']:.1f} % / {b['moderate']['energy_per_unit_fall_pct']['median']:.1f} % "
                  f"(median of 40 simulated factories)."]
    return "\n".join(L)


def main() -> None:
    m = model()
    out = os.path.join(os.path.dirname(__file__), "results")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "impact.json"), "w", encoding="utf-8") as fh:
        json.dump({"assumptions": ASSUME, "result": m}, fh, indent=2)
    text = report(m)
    with open(os.path.join(out, "impact.txt"), "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
