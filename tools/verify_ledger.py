"""Check a KAAN savings ledger without trusting the gateway that produced it.

    python tools/verify_ledger.py kaan_mv_ledger.csv [expected-head-hash]

For an auditor, lender or MRV agency. It needs only this file and a standard Python: it does not
import any KAAN code. It re-computes every row's SHA-256 hash from the row's own contents and the
hash of the row before it. If any row was edited, removed, inserted or re-ordered after it was
written, the chain breaks at that row.

Give the head hash you were sent separately (it is printed on the verification report) to also
prove that no rows were dropped from the end.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys

GENESIS = "0" * 64
HASHED = ("id", "asset_id", "cause", "alert_id", "t_start", "t_end", "kw_metered", "minutes", "kwh_saved",
          "rupees_saved", "kg_co2", "method", "evidence", "prev_hash")
INTS = ("id", "t_start", "t_end")
FLOATS = ("kw_metered", "minutes", "kwh_saved", "rupees_saved", "kg_co2")


def parse(raw: dict) -> dict:
    row = dict(raw)
    for k in INTS:
        row[k] = int(raw[k])
    for k in FLOATS:
        row[k] = float(raw[k])
    row["alert_id"] = int(raw["alert_id"]) if raw["alert_id"] not in ("", None) else None
    row["evidence"] = json.loads(raw["evidence"])
    return row


def row_hash(row: dict) -> str:
    payload = json.dumps({k: row[k] for k in HASHED}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify(path: str, expected_head: str | None = None) -> int:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [parse(r) for r in csv.DictReader(fh)]
    prev, kwh, rupees, co2 = GENESIS, 0.0, 0.0, 0.0
    by_cause: dict[str, float] = {}
    for n, r in enumerate(rows, start=1):
        if r["id"] != n:
            print(f"BROKEN at row {n}: row numbers are not consecutive (found id {r['id']})")
            return 1
        if r["prev_hash"] != prev:
            print(f"BROKEN at row {n}: it does not follow the row before it (a row was removed, inserted or re-ordered)")
            return 1
        if row_hash(r) != r["hash"]:
            print(f"BROKEN at row {n}: its contents do not match its hash (the row was edited)")
            return 1
        prev = r["hash"]
        kwh += r["kwh_saved"]
        rupees += r["rupees_saved"]
        co2 += r["kg_co2"]
        by_cause[r["cause"]] = by_cause.get(r["cause"], 0.0) + r["kwh_saved"]
    print(f"chain intact: {len(rows)} rows")
    print(f"head hash:    {prev}")
    print(f"totals:       {kwh:,.1f} kWh   Rs {rupees:,.0f}   {co2 / 1000:.3f} tCO2")
    for cause, v in sorted(by_cause.items(), key=lambda kv: -kv[1]):
        print(f"  {cause:<16}{v:>12,.1f} kWh")
    unconfirmed = sum(1 for r in rows if not r["evidence"].get("ack_by"))
    print(f"rows without a named person confirming them: {unconfirmed}")
    if expected_head:
        if expected_head.strip().lower() == prev:
            print("head hash matches the one you were given: nothing was dropped from the end")
        else:
            print("HEAD HASH DOES NOT MATCH the one you were given: rows are missing or this is a different ledger")
            return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(verify(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
