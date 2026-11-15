"""The M&V ledger: one append-only, hash-chained row per verified saving.

Every row says which asset, why, from when to when, the metered draw, the
minutes avoided and the kWh / rupees / CO2 credited - plus the evidence
(who acknowledged the alert, when the meter saw the motor stop). Each row's
hash covers the previous row's hash, so a row cannot be edited or removed
later without breaking the chain. That is what an auditor or an ADEETIE
MRV agency would check.
"""
from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64
_HASHED = ("id", "asset_id", "cause", "alert_id", "t_start", "t_end", "kw_metered",
           "minutes", "kwh_saved", "rupees_saved", "kg_co2", "method", "evidence", "prev_hash")


def row_hash(row: dict) -> str:
    payload = json.dumps({k: row[k] for k in _HASHED}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Ledger:
    def __init__(self, co2_kg_per_kwh: float, db=None):
        self.rows: list[dict] = []
        self.co2 = co2_kg_per_kwh
        self.db = db
        self.kwh = 0.0
        self.rupees = 0.0
        self.by_asset: dict[str, float] = {}
        self.by_cause: dict[str, float] = {}

    def __getstate__(self) -> dict:
        d = dict(self.__dict__)
        d["db"] = None
        return d

    def append(self, *, asset_id: str, cause: str, alert_id: int | None, t_start: int, t_end: int,
               kw_metered: float, minutes: float, kwh_saved: float, rupees_saved: float,
               method: str, evidence: dict) -> dict:
        row = {
            "id": len(self.rows) + 1, "asset_id": asset_id, "cause": cause, "alert_id": alert_id,
            "t_start": int(t_start), "t_end": int(t_end), "kw_metered": round(float(kw_metered), 3),
            "minutes": round(float(minutes), 1), "kwh_saved": round(float(kwh_saved), 3),
            "rupees_saved": round(float(rupees_saved), 2),
            "kg_co2": round(float(kwh_saved) * self.co2, 3), "method": method, "evidence": evidence,
            "prev_hash": self.rows[-1]["hash"] if self.rows else GENESIS,
        }
        row["hash"] = row_hash(row)
        self.rows.append(row)
        self.kwh += row["kwh_saved"]
        self.rupees += row["rupees_saved"]
        self.by_asset[asset_id] = self.by_asset.get(asset_id, 0.0) + row["kwh_saved"]
        self.by_cause[cause] = self.by_cause.get(cause, 0.0) + row["kwh_saved"]
        if self.db is not None:
            self.db.insert_event(row)
        return row

    def verify(self) -> dict:
        """Re-compute the whole chain. Returns {ok, rows, first_bad}."""
        prev = GENESIS
        for r in self.rows:
            if r["prev_hash"] != prev or row_hash(r) != r["hash"]:
                return {"ok": False, "rows": len(self.rows), "first_bad": r["id"]}
            prev = r["hash"]
        return {"ok": True, "rows": len(self.rows), "first_bad": None, "head": prev}

    def totals(self, t0: int | None = None, t1: int | None = None) -> dict:
        rows = [r for r in self.rows if (t0 is None or r["t_start"] >= t0) and (t1 is None or r["t_start"] < t1)]
        kwh = sum(r["kwh_saved"] for r in rows)
        return {"rows": len(rows), "kwh": kwh, "rupees": sum(r["rupees_saved"] for r in rows),
                "t_co2": kwh * self.co2 / 1000.0}
