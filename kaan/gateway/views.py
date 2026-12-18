"""Read-only views of the engine for the dashboard, the weekly report and exports."""
from __future__ import annotations

import csv
import io
import json

import numpy as np

from ..site import BREAK, DAY, MODE_NAMES, PROD, WEEK
from . import i18n
from .engine import IDLE_KINDS, RING, ZONE_KINDS, Engine

ACTION_TEXT = {
    "night": {"en": ("Switch off {names} at {time}", "≈ ₹{rs} a night when left on ({n} night{s} in the last 2 weeks)"),
              "hi": ("{names} को {time} बजे बंद करें", "चालू रहने पर ≈ ₹{rs} प्रति रात (पिछले 2 हफ्तों में {n} रातें)"),
              "ta": ("{names} — {time} மணிக்கு நிறுத்துங்கள்", "ஓடவிட்டால் ஒரு இரவுக்கு ≈ ₹{rs} (கடந்த 2 வாரங்களில் {n} இரவுகள்)")},
    "break": {"en": ("Switch off {names} in breaks", "≈ ₹{rs} a week running with nothing to do"),
              "hi": ("ब्रेक में {names} बंद करें", "बिना काम चलने से हफ्ते में ≈ ₹{rs}"),
              "ta": ("இடைவேளையில் {names} நிறுத்துங்கள்", "வேலையின்றி ஓடுவதால் வாரத்திற்கு ≈ ₹{rs}")},
}


def _f(v, nd=1):
    return None if v is None else round(float(v), nd)


def _time(eng: Engine) -> dict:
    s, t = eng.site, max(eng.t, 0)
    d = s.datetime(t)
    return {"t": int(t), "day": t // DAY + 1, "week": t // WEEK + 1, "date": d.strftime("%a %d %b %Y"),
            "hhmm": d.strftime("%H:%M"), "mode": MODE_NAMES[s.mode(t)], "phase": eng.phase(),
            "baseline_days": s.baseline_days, "peak": bool(s.week_peak[t % WEEK])}


def _days(eng: Engine, d0: int, d1: int):
    return [eng.days[d] for d in range(d0, d1) if d in eng.days]


def _period_totals(eng: Engine, d0: int, d1: int) -> dict:
    ds = _days(eng, d0, d1)
    z = np.zeros(eng.A)
    kwh = sum((g.kwh for g in ds), z)
    return {"kwh": float(kwh.sum()), "kwh_by_asset": kwh, "rupees": float(sum((g.cost for g in ds), z).sum()),
            "units": float(sum(g.units for g in ds)), "np_break": sum((g.np_break for g in ds), z),
            "np_after": sum((g.np_after for g in ds), z), "np_cost": sum((g.np_cost for g in ds), z),
            "peak_kwh": float(sum((g.peak_kwh for g in ds), z).sum()), "solar_kwh": float(sum((g.solar_kwh for g in ds), z).sum())}


def kpis(eng: Engine) -> dict:
    s = eng.site
    today = eng.cur
    cur_day = eng.cur_day or 0
    out = {"total_kw": _f(eng.kw.sum()), "today_kwh": _f(today.kwh.sum() if today else 0, 0),
           "today_rs": _f(today.cost.sum() if today else 0, 0), "open_alerts": sum(a["status"] == "open" for a in eng.alerts)}
    if eng.baseline is None:
        p = _period_totals(eng, 0, cur_day + 1)
        weeks = max((eng.t + 1) / WEEK, 1 / 7)
        waste_kwh, waste_rs = (p["np_break"] + p["np_after"]), p["np_cost"]
        out.update({"waste_week_kwh": _f(waste_kwh.sum() / weeks, 0), "waste_week_rs": _f(waste_rs.sum() / weeks, 0),
                    "waste_label": "so far, per week", "sec_index": None, "sec_raw_index": None,
                    "saved_kwh": 0, "saved_rs": 0, "saved_tco2": 0,
                    "sec": _f(p["kwh"] / p["units"], 3) if p["units"] > 0 else None})
        waste_by = waste_rs / weeks
        waste_kwh_by = waste_kwh / weeks
    else:
        b = eng.baseline
        waste_by = b["waste_rs"] / b["weeks"]
        waste_kwh_by = b["waste_kwh"] / b["weeks"]
        p = _period_totals(eng, s.baseline_days, cur_day + 1)
        tot = eng.ledger.totals()
        actual = p["kwh"]
        idx = 100.0 * (1.0 - tot["kwh"] / (actual + tot["kwh"])) if actual + tot["kwh"] > 0 else 100.0
        raw = 100.0 * (p["kwh"] / p["units"]) / b["sec"] if p["units"] > 0 and b["sec"] else None
        out.update({"waste_week_kwh": _f(b["waste_kwh"].sum() / b["weeks"], 0),
                    "waste_week_rs": _f(b["waste_rs"].sum() / b["weeks"], 0), "waste_label": "baseline week",
                    "sec_index": _f(idx, 1), "sec_raw_index": _f(raw, 1), "sec": _f(b["sec"], 3),
                    "saved_kwh": _f(tot["kwh"], 0), "saved_rs": _f(tot["rupees"], 0), "saved_tco2": _f(tot["t_co2"], 2),
                    "ledger_rows": tot["rows"]})
    last7 = _period_totals(eng, max(0, cur_day - 6), cur_day + 1)
    out["solar_pct"] = _f(100 * last7["solar_kwh"] / last7["kwh"], 0) if last7["kwh"] > 0 else None
    out["peak_pct"] = _f(100 * last7["peak_kwh"] / last7["kwh"], 0) if last7["kwh"] > 0 else None
    order = np.argsort(-waste_by)
    top = [{"asset_id": eng.ids[a], "name": s.assets[a].name, "rupees": _f(waste_by[a], 0), "kwh": _f(waste_kwh_by[a], 0)}
           for a in order[:5] if waste_by[a] > 0]
    rest = [a for a in order[5:] if waste_by[a] > 0]
    out["leaks"] = top
    out["leaks_other"] = {"n": len(rest), "rupees": _f(sum(waste_by[a] for a in rest), 0)}
    out["leaks_total"] = {"n": int((waste_by > 0).sum()), "rupees": _f(waste_by.sum(), 0)}
    return out


def actions(eng: Engine, lang: str = "en") -> list[dict]:
    """Today's actions: standing habits worth changing, then the open alerts that matter most."""
    s = eng.site
    lang = lang if lang in i18n.LANGS else "en"
    out = []
    t0 = max(0, eng.t - 14 * DAY)
    eps = [e for e in eng.episodes if e["start"] >= t0]
    night = [e for e in eps if e["kind"] == "overnight" and e["minutes"] >= 60]
    if night:
        nights = {(e["start"] - 360) // DAY for e in night}
        by = {}
        for e in night:
            by[e["asset"]] = by.get(e["asset"], 0.0) + e["rupees"]
        names = ", ".join(s.assets[a].name for a in sorted(by, key=by.get, reverse=True)[:3])
        end = max(b for _, b in s.shifts)
        ttl, sub = ACTION_TEXT["night"][lang]
        out.append({"kind": "night", "title": ttl.format(names=names, time=i18n.hhmm(end)),
                    "sub": sub.format(rs=i18n.rupees(sum(by.values()) / len(nights)), n=len(nights),
                                      s="" if len(nights) == 1 else "s")})
    brk = [e for e in eps if e["kind"] == "break_idle" and e["start"] >= eng.t - 7 * DAY]
    if brk:
        by = {}
        for e in brk:
            by[e["asset"]] = by.get(e["asset"], 0.0) + e["rupees"]
        names = ", ".join(s.assets[a].name for a in sorted(by, key=by.get, reverse=True)[:3])
        ttl, sub = ACTION_TEXT["break"][lang]
        out.append({"kind": "break", "title": ttl.format(names=names), "sub": sub.format(rs=i18n.rupees(sum(by.values())))})
    prio = {"critical": 0, "warn": 1, "info": 2}
    for al in sorted((a for a in eng.alerts if a["status"] == "open" and a["kind"] not in IDLE_KINDS),
                     key=lambda a: (prio[a["severity"]], -a["t_raised"])):
        r = i18n.render(al, s.assets[al["asset"]].name, lang)
        out.append({"kind": al["kind"], "title": r["action"], "sub": r["title"], "alert_id": al["id"]})
    return out[:6]


def assets(eng: Engine) -> list[dict]:
    s = eng.site
    today = eng.cur
    open_by = {}
    for al in eng.alerts:
        if al["status"] == "open":
            open_by[al["asset"]] = open_by.get(al["asset"], 0) + 1
    out = []
    for a, x in enumerate(s.assets):
        h = eng.health.get(a)
        state = "off" if not eng.on[a] else ("idle" if eng.nonprod[a] else "run")
        out.append({"id": x.id, "name": x.name, "kind": x.kind, "rated_kw": x.rated_kw, "panel": x.panel,
                    "location": x.location, "critical": x.critical, "kw": _f(eng.kw[a], 2), "pf": _f(eng.pf[a], 2), "state": state,
                    "load_pct": _f(100 * eng.kw[a] / eng.rated_in[a], 0),
                    "health": _f(h.health, 0) if h and h.health is not None else None,
                    "zone": h.zone if h else None, "anomaly": _f(eng.anomaly_score(a), 0),
                    "today_kwh": _f(today.kwh[a], 1) if today else 0,
                    "today_waste_kwh": _f(today.np_break[a] + today.np_after[a], 1) if today else 0,
                    "open_alerts": open_by.get(a, 0)})
    return out


def alert_view(eng: Engine, al: dict, lang: str) -> dict:
    s = eng.site
    r = i18n.render(al, s.assets[al["asset"]].name, lang)
    p = al["params"]
    return {"id": al["id"], "kind": al["kind"], "asset_id": al["asset_id"], "name": s.assets[al["asset"]].name,
            "t": al["t_raised"], "when": s.label(al["t_raised"]), "status": al["status"], "severity": al["severity"],
            "title": r["title"], "body": r["body"], "action": r["action"], "steps": r["steps"],
            "cost": p.get("cost") or p.get("cost_week") or p.get("save_month"),
            "cost_unit": "week" if "cost_week" in p else "month" if "save_month" in p else "now",
            "saved_rupees": al["saved_rupees"], "saved_kwh": al["saved_kwh"], "wasted_kwh": al["wasted_kwh"],
            "ack_by": al["ack_by"], "ack_when": s.label(al["ack_t"]) if al["ack_t"] is not None else None,
            "group": "energy" if al["kind"] in IDLE_KINDS + ("leak", "peak_shift", "drawing_more") else "health"}


def alerts(eng: Engine, lang: str = "en", limit: int = 80) -> dict:
    open_ = [alert_view(eng, a, lang) for a in reversed(eng.alerts) if a["status"] == "open"]
    hist = []
    for a in reversed(eng.alerts):
        if a["status"] != "open":
            hist.append(alert_view(eng, a, lang))
            if len(hist) >= limit:
                break
    counts = {}
    for a in eng.alerts:
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    return {"open": open_, "history": hist, "counts": counts, "total": len(eng.alerts)}


def ledger(eng: Engine, limit: int = 300) -> dict:
    s = eng.site
    L = eng.ledger
    rows = []
    for r in reversed(L.rows[-limit:]):
        rows.append({**{k: r[k] for k in ("id", "asset_id", "cause", "alert_id", "kw_metered", "minutes", "kwh_saved",
                                           "rupees_saved", "kg_co2", "method", "evidence")},
                     "start": s.label(r["t_start"]), "end": s.label(r["t_end"]), "hash": r["hash"][:12]})
    tot = L.totals()
    return {"rows": rows, "total_rows": len(L.rows), "kwh": _f(tot["kwh"], 1), "rupees": _f(tot["rupees"], 0),
            "t_co2": _f(tot["t_co2"], 3), "by_cause": {k: _f(v, 1) for k, v in sorted(L.by_cause.items(), key=lambda kv: -kv[1])},
            "verify": L.verify(), "measures": [
                {"cause": m["cause"], "asset_id": eng.ids[m["asset"]], "since": s.label(m["t"]), "by": m["by"],
                 "before": _f(m["pre"], 2), "delta": _f(m["delta"], 2), "kwh": _f(m["kwh"], 1), "rupees": _f(m["rupees"], 0)}
                for m in eng.measures]}


def ledger_csv(eng: Engine) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["id", "asset_id", "cause", "alert_id", "t_start", "t_end", "kw_metered", "minutes", "kwh_saved",
            "rupees_saved", "kg_co2", "method", "evidence", "prev_hash", "hash"]
    w.writerow(cols + ["start_local", "end_local"])
    for r in eng.ledger.rows:
        cells = [json.dumps(r[c], sort_keys=True) if c == "evidence" else ("" if r[c] is None else r[c]) for c in cols]
        w.writerow(cells + [eng.site.datetime(r["t_start"]).isoformat(), eng.site.datetime(r["t_end"]).isoformat()])
    return buf.getvalue()


def mv_report(eng: Engine) -> dict:
    """Everything an auditor, lender or MRV agency needs to check the savings claim."""
    s, L = eng.site, eng.ledger
    t = max(eng.t, 0)
    cur = eng.cur_day or 0
    tot = L.totals()
    b = eng.baseline
    causes: dict[str, dict] = {}
    people: dict[str, int] = {}
    by_asset: dict[str, dict] = {}
    for r in L.rows:
        c = causes.setdefault(r["cause"], {"cause": r["cause"], "rows": 0, "kwh": 0.0, "rupees": 0.0, "method": r["method"]})
        c["rows"] += 1
        c["kwh"] += r["kwh_saved"]
        c["rupees"] += r["rupees_saved"]
        who = r["evidence"].get("ack_by") or "nobody named"
        people[who] = people.get(who, 0) + 1
        m = by_asset.setdefault(r["asset_id"], {"asset_id": r["asset_id"], "rows": 0, "kwh": 0.0, "rupees": 0.0})
        m["rows"] += 1
        m["kwh"] += r["kwh_saved"]
        m["rupees"] += r["rupees_saved"]
    kinds: dict[str, dict] = {}
    for al in eng.alerts:
        k = kinds.setdefault(al["kind"], {"kind": al["kind"], "raised": 0})
        k["raised"] += 1
        k[al["status"]] = k.get(al["status"], 0) + 1
    result = None
    if b is not None:
        p = _period_totals(eng, s.baseline_days, cur + 1)
        used = p["kwh"]
        result = {"days": cur + 1 - s.baseline_days, "kwh_used": _f(used, 0), "units": _f(p["units"], 0),
                  "saved_kwh": _f(tot["kwh"], 1), "saved_rs": _f(tot["rupees"], 0), "t_co2": _f(tot["t_co2"], 3),
                  "saved_pct": _f(100 * tot["kwh"] / (used + tot["kwh"]), 2) if used + tot["kwh"] > 0 else 0,
                  "index_verified": _f(100 * (1 - tot["kwh"] / (used + tot["kwh"])), 1) if used + tot["kwh"] > 0 else 100,
                  "index_raw": _f(100 * (p["kwh"] / p["units"]) / b["sec"], 1) if p["units"] > 0 and b["sec"] else None}

    def full(r):
        return {**{k: r[k] for k in ("id", "asset_id", "cause", "kw_metered", "minutes", "kwh_saved", "rupees_saved", "hash")},
                "start": s.label(r["t_start"]), "by": r["evidence"].get("ack_by")}

    name = {a.id: a.name for a in s.assets}
    return {
        "site": {"id": s.id, "name": s.name, "cluster": s.cluster, "unit": s.unit_name, "n_assets": eng.A,
                 "connected_kw": float(eng.rated.sum()), "tariff": s.tariff.base, "peak_adder": s.tariff.peak_adder,
                 "co2": s.tariff.co2_kg_per_kwh},
        "generated": s.label(t), "generated_date": s.datetime(t).strftime("%d %b %Y %H:%M"),
        "period": {"baseline_from": s.datetime(0).strftime("%d %b %Y"),
                   "baseline_to": s.datetime(s.baseline_days * DAY - 1).strftime("%d %b %Y"),
                   "from": s.datetime(s.baseline_days * DAY).strftime("%d %b %Y"), "to": s.datetime(t).strftime("%d %b %Y")},
        "baseline": None if b is None else {
            "days": b["days"], "kwh": _f(b["kwh"], 0), "units": _f(b["units"], 0), "sec": _f(b["sec"], 3),
            "waste_kwh_week": _f(b["waste_kwh"].sum() / b["weeks"], 0), "waste_rs_week": _f(b["waste_rs"].sum() / b["weeks"], 0)},
        "result": result, "chain": L.verify(),
        "causes": sorted(({**c, "kwh": _f(c["kwh"], 1), "rupees": _f(c["rupees"], 0)} for c in causes.values()), key=lambda c: -c["kwh"]),
        "assets": sorted(({**m, "name": name.get(m["asset_id"], m["asset_id"]), "kwh": _f(m["kwh"], 1), "rupees": _f(m["rupees"], 0)}
                          for m in by_asset.values()), key=lambda m: -m["kwh"]),
        "alerts": sorted(kinds.values(), key=lambda k: -k["raised"]),
        "people": sorted(({"name": k, "rows": v} for k, v in people.items()), key=lambda x: -x["rows"]),
        "measures": ledger(eng, 1)["measures"],
        "rows_first": [full(r) for r in L.rows[:5]], "rows_last": [full(r) for r in L.rows[-5:]] if len(L.rows) > 5 else [],
        "rules": {"hits": 3, "ack_window_min": 15, "baseline_days": s.baseline_days},
    }


def kit(eng: Engine) -> dict:
    """Are the nodes reporting? For install day and for the bench."""
    s = eng.site
    t = max(eng.t, 0)
    panels: dict[str, dict] = {}
    for a, x in enumerate(s.assets):
        p = panels.setdefault(x.panel, {"panel": x.panel, "motors": [], "silent": [], "age_min": 0})
        p["motors"].append(x.id)
        last = int(eng.last_energy_t[a])
        age = None if last < 0 else t - last
        if age is None or age > 5:
            p["silent"].append(x.id)
        p["age_min"] = None if (age is None or p["age_min"] is None) else max(p["age_min"], age)
    nodes = []
    for nid, a in sorted(eng.node_map.items()):
        h = eng.health[a]
        age = None if h.last_seen is None else t - h.last_seen
        nodes.append({"node_id": nid, "asset_id": s.assets[a].id, "name": s.assets[a].name,
                      "last_seen": s.label(h.last_seen) if h.last_seen is not None else None, "age_min": age,
                      "battery_v": None if h.battery_mv is None else round(h.battery_mv / 1000.0, 2),
                      "low_battery": h.battery_mv is not None and h.battery_mv < 3300,
                      "status": "never heard" if age is None else ("silent" if age > 7 * 60 else "reporting"),
                      "captures": len(h.hist)})
    return {"panels": list(panels.values()), "health_nodes": nodes, "now": s.label(t)}


def _ring_series(eng: Engine, col, hours: int, step: int = 5) -> list:
    t1 = eng.t
    n = min(hours * 60, RING - 1, t1 + 1)
    if n <= 0:
        return []
    ts = np.arange(t1 - n + 1, t1 + 1)
    v = eng.ring[ts % RING]
    v = v.sum(axis=1) if col is None else v[:, col]
    k = (n // step) * step
    if k == 0:
        return []
    v = v[-k:].reshape(-1, step).mean(axis=1)
    tt = ts[-k:].reshape(-1, step)[:, 0]
    return [[int(a), round(float(b), 2)] for a, b in zip(tt, v)]


def site_series(eng: Engine, hours: int = 24) -> dict:
    s = eng.site
    ser = _ring_series(eng, None, hours)
    modes = [int(s.week_mode[t % WEEK]) for t, _ in ser]
    return {"kw": ser, "mode": modes}


def daily(eng: Engine, n: int = 35) -> list[dict]:
    cur = eng.cur_day or 0
    saved = {}
    for r in eng.ledger.rows:
        d = r["t_start"] // DAY
        saved[d] = saved.get(d, 0.0) + r["kwh_saved"]
    out = []
    for d in range(max(0, cur - n + 1), cur + 1):
        g = eng.days.get(d)
        if g is None:
            continue
        out.append({"day": d + 1, "kwh": _f(g.kwh.sum(), 0), "waste": _f((g.np_break + g.np_after).sum(), 0),
                    "saved": _f(saved.get(d, 0.0), 0), "units": _f(g.units, 0),
                    "sec": _f(g.kwh.sum() / g.units, 3) if g.units > 0 else None,
                    "leak_kw": _f(g.leak_kw, 2), "baseline": d < eng.site.baseline_days})
    return out


def asset_detail(eng: Engine, asset_id: str, lang: str = "en") -> dict:
    s = eng.site
    a = eng.idx[asset_id]
    x = s.assets[a]
    h = eng.health.get(a)
    cur = eng.cur_day or 0
    wk = _period_totals(eng, max(0, cur - 6), cur + 1)
    out = {"id": x.id, "name": x.name, "kind": x.kind, "rated_kw": x.rated_kw, "panel": x.panel, "rpm": x.rpm,
           "bearing": x.bearing, "critical": x.critical, "kw": _f(eng.kw[a], 2), "pf": _f(eng.pf[a], 2),
           "location": x.location, "ct_amps": x.ct_amps,
           "series": _ring_series(eng, a, 24, 2), "week_kwh": _f(wk["kwh_by_asset"][a], 0),
           "week_waste_kwh": _f(wk["np_break"][a] + wk["np_after"][a], 0), "week_waste_rs": _f(wk["np_cost"][a], 0),
           "saved_kwh": _f(eng.ledger.by_asset.get(x.id, 0.0), 1), "kwh_total": _f(eng.kwh_total[a], 0),
           "energy_model": None, "health": None,
           "alerts": [alert_view(eng, al, lang) for al in reversed(eng.alerts) if al["asset"] == a][:12]}
    if a in eng.e_model:
        al_, be, sd = eng.e_model[a]
        out["energy_model"] = {"alpha": _f(al_, 3), "beta": _f(be, 3), "s": _f(sd, 3), "score": _f(eng.e_score[a], 0)}
    if h is not None:
        hist = list(h.hist)[-240:]
        from ..bearing import orders_for, zone_limits
        out["health"] = {
            "index": _f(h.health, 0) if h.health is not None else None, "zone": h.zone, "anomaly": _f(h.anomaly, 0),
            "battery_mv": h.battery_mv, "last_seen": s.label(h.last_seen) if h.last_seen is not None else None,
            "limits": zone_limits(x.rated_kw, x.foundation), "baseline_ready": h.base is not None,
            "orders": {k: _f(v, 3) for k, v in orders_for(x.bearing).items()},
            "last": {k: _f(v, 3) for k, v in h.last.items() if isinstance(v, (int, float))} if h.last else None,
            "hist": [[r["t_min"], _f(r["vel_rms"], 3), _f(r["env_max"], 2), _f(r["temp_c"], 1), _f(r["health"], 0),
                      _f(r["hf_rms"] * 1000, 2)] for r in hist]}
    return out


def weekly(eng: Engine, week: int, lang: str = "en") -> dict:
    """Weekly report for week number `week` (1-based; week 1 starts on Day 1)."""
    s = eng.site
    d0, d1 = (week - 1) * 7, week * 7
    p = _period_totals(eng, d0, d1)
    waste = p["np_break"] + p["np_after"]
    order = np.argsort(-p["np_cost"])
    led = eng.ledger.totals(d0 * DAY, d1 * DAY)
    by_cause = {}
    for r in eng.ledger.rows:
        if d0 * DAY <= r["t_start"] < d1 * DAY:
            c = by_cause.setdefault(r["cause"], {"kwh": 0.0, "rupees": 0.0, "rows": 0})
            c["kwh"] += r["kwh_saved"]
            c["rupees"] += r["rupees_saved"]
            c["rows"] += 1
    al = [a for a in eng.alerts if d0 * DAY <= a["t_raised"] < d1 * DAY]
    counts = {}
    for a in al:
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    b = eng.baseline
    sec = p["kwh"] / p["units"] if p["units"] > 0 else None
    return {
        "week": week, "from": s.datetime(d0 * DAY).strftime("%d %b"), "to": s.datetime(d1 * DAY - 1).strftime("%d %b %Y"),
        "complete": eng.t >= d1 * DAY - 1, "is_baseline": d1 <= s.baseline_days,
        "kwh": _f(p["kwh"], 0), "rupees": _f(p["rupees"], 0), "units": _f(p["units"], 0), "sec": _f(sec, 3),
        "sec_baseline": _f(b["sec"], 3) if b else None,
        "sec_raw_index": _f(100 * sec / b["sec"], 1) if b and sec else None,
        "sec_verified_index": _f(100 * (1 - led["kwh"] / (p["kwh"] + led["kwh"])), 1) if p["kwh"] > 0 else None,
        "t_co2": _f(p["kwh"] * s.tariff.co2_kg_per_kwh / 1000, 2),
        "waste_kwh": _f(waste.sum(), 0), "waste_rs": _f(p["np_cost"].sum(), 0),
        "waste_break_kwh": _f(p["np_break"].sum(), 0), "waste_after_kwh": _f(p["np_after"].sum(), 0),
        "waste_top": [{"asset_id": eng.ids[a], "name": s.assets[a].name, "kwh": _f(waste[a], 0), "rupees": _f(p["np_cost"][a], 0)}
                      for a in order[:5] if p["np_cost"][a] > 0],
        "saved_kwh": _f(led["kwh"], 0), "saved_rs": _f(led["rupees"], 0), "saved_tco2": _f(led["t_co2"], 3),
        "saved_by_cause": {k: {"kwh": _f(v["kwh"], 0), "rupees": _f(v["rupees"], 0), "rows": v["rows"]} for k, v in by_cause.items()},
        "solar_pct": _f(100 * p["solar_kwh"] / p["kwh"], 0) if p["kwh"] > 0 else None,
        "peak_pct": _f(100 * p["peak_kwh"] / p["kwh"], 0) if p["kwh"] > 0 else None,
        "alerts": {"raised": len(al), **counts},
        "days": [x for x in daily(eng, 400) if d0 < x["day"] <= d1],
    }


def overview(eng: Engine, lang: str = "en") -> dict:
    with eng.lock:
        s = eng.site
        latest = None
        if eng.alerts:
            al = eng.alerts[-1]
            latest = {"id": al["id"], "severity": al["severity"], "kind": al["kind"],
                      "title": i18n.render(al, s.assets[al["asset"]].name, lang)["title"]}
        return {"site": {"id": s.id, "name": s.name, "cluster": s.cluster, "unit": s.unit_name,
                         "n_assets": eng.A, "connected_kw": float(eng.rated.sum()), "tariff": s.tariff.base,
                         "co2": s.tariff.co2_kg_per_kwh, "staff": s.staff},
                "payback": payback(eng),
                "latest_alert": latest,
                "time": _time(eng), "kpi": kpis(eng), "actions": actions(eng, lang), "assets": assets(eng),
                "leads": eng.leads, "series": site_series(eng, 24), "daily": daily(eng)}


def floor(eng: Engine, lang: str = "en") -> dict:
    """The shop-floor wall screen: what needs a person's hands right now, readable from five metres."""
    from ..site import SHUT
    with eng.lock:
        s, t = eng.site, max(eng.t, 0)
        today0 = (t // DAY) * DAY
        ks = np.arange(t - 2 * DAY, t + 31)               # the latest close, looking up to 30 minutes ahead
        m = s.week_mode[ks % WEEK]
        closes = ks[1:][(m[1:] == SHUT) & (m[:-1] != SHUT)]
        end = int(closes[-1]) if closes.size and closes[-1] >= 0 else None
        lock_window = end is not None and end - 30 <= t < end + 8 * 60
        idle, lockup = [], []
        for a, x in enumerate(s.assets):
            if not eng.on[a]:
                continue
            row = {"id": x.id, "name": x.name, "location": x.location, "kw": _f(eng.kw[a], 1)}
            if eng.nonprod[a]:
                idle.append(row)
            if lock_window:
                lockup.append(row)
        today = eng.cur
        np_kwh = float((today.np_break + today.np_after).sum()) if today else 0.0
        saved = sum(r["rupees_saved"] for r in eng.ledger.rows if r["t_start"] >= today0)
        open_ = [alert_view(eng, al, lang) for al in reversed(eng.alerts) if al["status"] == "open"]
        for v in open_:
            x = s.assets[eng.idx[v["asset_id"]]]
            v["location"], v["open_min"] = x.location, t - v["t"]
        latest = eng.alerts[-1]["id"] if eng.alerts else 0
        return {"site": s.name, "time": _time(eng), "kw": _f(eng.kw.sum(), 0), "idle": idle,
                "lockup": {"show": bool(lock_window), "closes": s.label(end) if end is not None else None,
                           "after_close": bool(end is not None and t >= end), "still_on": lockup},
                "alerts": [{k: v[k] for k in ("id", "asset_id", "name", "location", "title", "action", "severity", "open_min", "ack_by")}
                           for v in open_[:6]],
                "today": {"waste_kwh": _f(np_kwh, 0), "waste_rs": _f(float(today.np_cost.sum()) if today else 0, 0),
                          "saved_rs": _f(saved, 0)}, "latest_alert": latest}


MONTH = 30.44 * DAY


def payback(eng: Engine) -> dict:
    """The owner's question: is this kit paying for itself, and when is it paid off?"""
    s, t = eng.site, max(eng.t, 0)
    sub_month = s.subscription_rs_motor_month * eng.A
    spent = s.kit_cost_rs + sub_month * t / MONTH
    saved = float(eng.ledger.totals()["rupees"])
    out = {"kit_rs": _f(s.kit_cost_rs, 0), "sub_month_rs": _f(sub_month, 0), "sub_to_date_rs": _f(spent - s.kit_cost_rs, 0),
           "spent_rs": _f(spent, 0), "saved_rs": _f(saved, 0), "pct": _f(100 * saved / spent, 0) if spent else None,
           "per_month_rs": None, "net_month_rs": None, "months_to_go": None, "paid_off_by": None, "paid_back": saved >= spent}
    live_from = s.baseline_days * DAY
    if t - live_from >= 2 * DAY:
        t0 = max(live_from, t - 28 * DAY)
        recent = sum(r["rupees_saved"] for r in eng.ledger.rows if r["t_start"] >= t0)
        per_month = recent / ((t - t0) / DAY) * (MONTH / DAY)
        net = per_month - sub_month
        out.update({"per_month_rs": _f(per_month, 0), "net_month_rs": _f(net, 0)})
        if saved < spent and net > 0:
            m = (spent - saved) / net
            out["months_to_go"] = _f(m, 1)
            out["paid_off_by"] = s.datetime(int(t + m * MONTH)).strftime("%b %Y")
    return out


_SUMMARY = {
    "en": {"head": "KAAN, {site}, week {week}", "saved": "Saved and proven: {rs} ({kwh} kWh) this week, {total} so far.",
           "waste": "Still wasted running with nothing to do: {rs} this week. Biggest: {top}.",
           "alerts": "Open alerts: {n}. {list}", "none": "No open alerts.",
           "pay": "Kit paid back {pct}%.", "pay_by": "Kit paid back {pct}%; on track to be paid off by {when}."},
    "hi": {"head": "KAAN, {site}, हफ्ता {week}", "saved": "बचत, प्रमाण सहित: इस हफ्ते {rs} ({kwh} kWh), अब तक {total}।",
           "waste": "बिना काम चलने में अब भी बर्बाद: इस हफ्ते {rs}। सबसे ज़्यादा: {top}।",
           "alerts": "खुले अलर्ट: {n}। {list}", "none": "कोई खुला अलर्ट नहीं।",
           "pay": "किट की {pct}% लागत वसूल।", "pay_by": "किट की {pct}% लागत वसूल; {when} तक पूरी वसूल होने की राह पर।"},
    "ta": {"head": "KAAN, {site}, வாரம் {week}", "saved": "சேமிப்பு, சான்றுடன்: இந்த வாரம் {rs} ({kwh} kWh), இதுவரை {total}.",
           "waste": "வேலையின்றி ஓடி இன்னும் வீண்: இந்த வாரம் {rs}. அதிகம்: {top}.",
           "alerts": "திறந்த எச்சரிக்கைகள்: {n}. {list}", "none": "திறந்த எச்சரிக்கை இல்லை.",
           "pay": "கிட் செலவில் {pct}% திரும்பியது.", "pay_by": "கிட் செலவில் {pct}% திரும்பியது; {when}க்குள் முழுதும் திரும்பும்."},
}


def _rs(v) -> str:
    return "₹" + i18n.rupees(float(v or 0))


def summary(eng: Engine, lang: str = "en") -> dict:
    """A short weekly message the owner can forward to a partner, a banker or the family WhatsApp group."""
    L = _SUMMARY.get(lang, _SUMMARY["en"])
    with eng.lock:
        s = eng.site
        wk = max(1, (max(eng.t, 0) // DAY) // 7 + 1)
        w = weekly(eng, wk, lang)
        tot = eng.ledger.totals()
        pb = payback(eng)
        open_ = [alert_view(eng, a, lang) for a in eng.alerts if a["status"] == "open"]
    lines = [L["head"].format(site=s.name, week=wk)]
    if not w.get("is_baseline"):
        lines.append(L["saved"].format(rs=_rs(w["saved_rs"]), kwh=int(round(w["saved_kwh"])), total=_rs(tot["rupees"])))
    top = ", ".join(f"{x['name']} {_rs(x['rupees'])}" for x in (w.get("waste_top") or [])[:2]) or "–"
    lines.append(L["waste"].format(rs=_rs(w["waste_rs"]), top=top))
    lines.append(L["alerts"].format(n=len(open_), list="; ".join(a["title"] for a in open_[:3])) if open_ else L["none"])
    if not w.get("is_baseline"):
        lines.append((L["pay_by"] if pb["paid_off_by"] else L["pay"]).format(pct=int(pb["pct"] or 0), when=pb["paid_off_by"]))
    return {"text": "\n".join(lines), "week": wk}
