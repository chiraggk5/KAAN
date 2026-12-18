"""Site configuration: assets, nodes, tariff and the shift calendar.

Time is kept as whole minutes since the site epoch (a Monday, 00:00 local).
Minute 0 is Day 1 of the baseline.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

import numpy as np

PROD, BREAK, SHUT = 0, 1, 2
MODE_NAMES = {PROD: "production", BREAK: "break", SHUT: "shut"}
DAY = 1440
WEEK = 7 * DAY


@dataclass
class Asset:
    id: str
    name: str
    kind: str                 # compressor | pump | fan | blower | hydraulic | mixer | conveyor | machine
    rated_kw: float           # nameplate shaft power
    panel: str                # which panel energy node meters it
    role: str = "process"     # process | utility | compressor | flexible
    critical: bool = False    # gets a health node
    off_in_breaks: bool = True        # nothing to do during breaks -> should be off
    after_hours: str = "overrun"      # 'overrun' (drifts off by itself) or 'overnight' (stays on till morning)
    rpm: float = 1480.0
    bearing: str = "6205"
    foundation: str = "rigid"
    throttled: bool = False   # site-survey flag: flow controlled by a valve / damper
    node_id: int | None = None        # health node id; None = numbered 101.. in the order motors are listed
    location: str = ""                # where a person finds it: "Compressor room", "Melt shop, east wall"
    channel: int | None = None        # input on its panel node (0-5); None = the order motors are listed on that panel
    ct_amps: float = 100.0            # primary rating of the clip-on CT fitted on this motor
    # --- nameplate-ish electrical data ---
    eff: float = 0.90
    pf_loaded: float = 0.85
    # --- used only by the plant twin (how this motor behaves in the simulated factory) ---
    load_frac: float = 0.80   # loaded shaft power as a fraction of rated
    idle_frac: float = 0.45   # draw when on with nothing to do, as a fraction of loaded draw
    fixed_share: float = 0.6  # share of loaded draw that does not scale with throughput


@dataclass
class Tariff:
    base: float = 8.00                     # Rs/kWh, all-in
    peak_windows: list[tuple[int, int]] = field(default_factory=lambda: [(18 * 60, 22 * 60)])
    peak_adder: float = 1.875              # Rs/kWh: TN HT +25 % on the Rs 7.50 energy charge
    solar_window: tuple[int, int] = (9 * 60, 17 * 60)
    solar_adder: float = 0.0               # set negative where the state gives a solar-hour rebate
    co2_kg_per_kwh: float = 0.710          # CEA CO2 Baseline Database v21.0 (FY2024-25)


@dataclass
class Site:
    id: str = "demo-01"
    name: str = "Sri Lakshmi Castings (demo)"
    cluster: str = "Coimbatore foundry & engineering"
    epoch: str = "2026-11-02"              # a Monday; Day 1 of the baseline
    baseline_days: int = 14
    shifts: list[tuple[int, int]] = field(default_factory=lambda: [(6 * 60, 14 * 60), (14 * 60, 22 * 60)])
    breaks: list[tuple[int, int]] = field(default_factory=lambda: [
        (8 * 60, 8 * 60 + 15), (10 * 60 + 30, 11 * 60), (12 * 60 + 45, 13 * 60),
        (16 * 60, 16 * 60 + 15), (18 * 60 + 30, 19 * 60), (20 * 60 + 45, 21 * 60)])
    work_days: list[int] = field(default_factory=lambda: [0, 1, 2, 3, 4, 5])   # Mon..Sat
    tariff: Tariff = field(default_factory=Tariff)
    assets: list[Asset] = field(default_factory=list)
    unit_name: str = "castings"
    # --- people, and what KAAN costs this factory (for the owner's payback card) ---
    staff: list[dict] = field(default_factory=list)        # [{"name", "role"}]: tap-to-pick names for the ledger
    recipients: list[dict] = field(default_factory=list)   # [{"name", "phone", "lang", "send"}]: text-message alerts
    kit_cost_rs: float = 80000.0
    subscription_rs_motor_month: float = 300.0
    # --- how phones on the shop floor reach the gateway (printed on the QR labels) ---
    gateway_url: str = "http://192.168.4.1:8000"
    wifi_ssid: str = "KAAN-GATEWAY"
    wifi_password: str = ""

    # ------------------------------------------------------------------ helpers
    def __post_init__(self):
        self._build_calendar()

    def _build_calendar(self) -> None:
        mode = np.full(WEEK, SHUT, dtype=np.int8)
        for d in self.work_days:
            for a, b in self.shifts:
                mode[d * DAY + a: d * DAY + b] = PROD
            for a, b in self.breaks:
                mode[d * DAY + a: d * DAY + b] = BREAK
        self.week_mode = mode
        # for every minute of the week: minutes until the plant is next in production
        to_prod = np.zeros(WEEK, dtype=np.int32)
        nxt = None
        for i in range(2 * WEEK - 1, -1, -1):
            j = i % WEEK
            if mode[j] == PROD:
                nxt = i
            if i < WEEK:
                to_prod[j] = (nxt - i) if nxt is not None else 0
        self.week_to_prod = to_prod
        mod = np.arange(WEEK) % DAY
        peak = np.zeros(WEEK, dtype=bool)
        for a, b in self.tariff.peak_windows:
            peak |= (mod >= a) & (mod < b)
        self.week_peak = peak
        sa, sb = self.tariff.solar_window
        self.week_solar = (mod >= sa) & (mod < sb)
        self.week_rate = (self.tariff.base + peak * self.tariff.peak_adder
                          + self.week_solar * self.tariff.solar_adder).astype(np.float64)

    def mode(self, t: int) -> int:
        return int(self.week_mode[t % WEEK])

    def next_production(self, t: int) -> int:
        """First minute >= t at which the plant is in production."""
        return t + int(self.week_to_prod[t % WEEK])

    def next_morning(self, t: int) -> int:
        """First minute after t at which a first shift would start (working day or not)."""
        m0 = min(a for a, _ in self.shifts)
        nxt = (t // DAY) * DAY + m0
        return nxt if nxt > t else nxt + DAY

    def rate(self, t: int) -> float:
        return float(self.week_rate[t % WEEK])

    def cost(self, t0: int, t1: int, kw: float) -> float:
        """Rupee cost of drawing kw from minute t0 to t1 (exclusive), ToD-aware."""
        if t1 <= t0:
            return 0.0
        idx = np.arange(t0, t1) % WEEK
        return float(self.week_rate[idx].sum() * kw / 60.0)

    def asset_index(self) -> dict[str, int]:
        return {a.id: i for i, a in enumerate(self.assets)}

    def datetime(self, t: int) -> dt.datetime:
        return dt.datetime.fromisoformat(self.epoch) + dt.timedelta(minutes=int(t))

    def label(self, t: int) -> str:
        d = self.datetime(t)
        return f"Day {t // DAY + 1} {d:%a %H:%M}"

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def default_site() -> Site:
    """The reference 15-motor factory: 176.5 kW connected, two shifts, six days."""
    A = Asset
    assets = [
        A("C1", "Compressor C1", "compressor", 37.0, "PN-A", role="compressor", critical=True,
          off_in_breaks=False, after_hours="overnight", rpm=2960, bearing="6311", eff=0.92, pf_loaded=0.86),
        A("C2", "Compressor C2", "compressor", 22.0, "PN-A", role="compressor", critical=True,
          off_in_breaks=False, after_hours="overnight", rpm=2950, bearing="6309", eff=0.91, pf_loaded=0.85),
        A("W1", "Cooling pump W1", "pump", 11.0, "PN-A", role="utility", critical=True, off_in_breaks=False,
          after_hours="overnight", rpm=1460, bearing="6208", throttled=True, eff=0.88, load_frac=0.94, fixed_share=1.0),
        A("W2", "Cooling pump W2", "pump", 11.0, "PN-A", role="utility", off_in_breaks=False,
          after_hours="overnight", rpm=1460, bearing="6208", throttled=True, eff=0.88, load_frac=0.94, fixed_share=1.0),
        A("F1", "Tower fan F1", "fan", 5.5, "PN-A", role="utility", off_in_breaks=False,
          after_hours="overnight", rpm=1450, bearing="6206", eff=0.88, load_frac=0.90, fixed_share=1.0),
        A("B1", "Dust-collector blower B1", "blower", 15.0, "PN-B", critical=True, rpm=1470, bearing="6309",
          throttled=True, eff=0.88, load_frac=0.92, idle_frac=0.95, fixed_share=1.0),
        A("B2", "Exhaust blower B2", "blower", 7.5, "PN-B", rpm=1450, bearing="6206",
          eff=0.88, load_frac=0.88, idle_frac=0.95, fixed_share=1.0),
        A("P1", "Hydraulic pack P1", "hydraulic", 11.0, "PN-B", critical=True, rpm=1460, bearing="6208",
          eff=0.88, load_frac=0.82, idle_frac=0.50),
        A("T1", "Tank pump T1", "pump", 5.5, "PN-B", role="flexible", off_in_breaks=False, rpm=2900,
          bearing="6206", eff=0.88, load_frac=0.93, fixed_share=1.0),
        A("X1", "Coolant pump X1", "pump", 1.5, "PN-B", rpm=2850, bearing="6205", eff=0.85, load_frac=0.88,
          idle_frac=0.92, fixed_share=1.0),
        A("P2", "Hydraulic pack P2", "hydraulic", 11.0, "PN-C", rpm=1460, bearing="6208",
          eff=0.88, load_frac=0.82, idle_frac=0.50),
        A("M1", "Sand mixer M1", "mixer", 15.0, "PN-C", critical=True, rpm=1470, bearing="6309",
          eff=0.88, load_frac=0.88, idle_frac=0.50),
        A("G1", "Shot blast G1", "machine", 15.0, "PN-C", rpm=1470, bearing="6309", eff=0.88, load_frac=0.90, idle_frac=0.55),
        A("K1", "Conveyor K1", "conveyor", 5.5, "PN-C", rpm=1450, bearing="6206", eff=0.88, load_frac=0.80, idle_frac=0.60),
        A("K2", "Conveyor K2", "conveyor", 3.0, "PN-C", rpm=1430, bearing="6205", eff=0.86, load_frac=0.80, idle_frac=0.60),
    ]
    assert abs(sum(a.rated_kw for a in assets) - 176.5) < 1e-9
    where = {"C1": "Compressor room", "C2": "Compressor room", "W1": "Cooling tower, behind melt shop",
             "W2": "Cooling tower, behind melt shop", "F1": "Cooling tower, top deck", "B1": "Fettling bay, dust collector",
             "B2": "Melt shop roof", "P1": "Moulding line 1", "T1": "Water tank, south yard", "X1": "Machine shop",
             "P2": "Moulding line 2", "M1": "Sand plant", "G1": "Fettling bay", "K1": "Sand plant to moulding line",
             "K2": "Knock-out to fettling"}
    sizes = (5, 10, 20, 30, 50, 60, 100, 150, 200, 300, 400)
    for a in assets:
        a.location = where[a.id]
        fla = a.rated_kw * 1000.0 / a.eff / (3 ** 0.5 * 415.0 * max(a.pf_loaded, 0.3))
        a.ct_amps = float(next((c for c in sizes if c >= 1.25 * fla), sizes[-1]))
    staff = [{"name": "Murugan", "role": "Maintenance"}, {"name": "Selvi", "role": "Shift supervisor"},
             {"name": "Ravi", "role": "Electrician"}, {"name": "Karthik", "role": "Machine operator"},
             {"name": "Natarajan", "role": "Owner"}]
    recipients = [
        {"name": "Natarajan (owner)", "phone": "+91 98XXX XX101", "lang": "ta", "send": ["overnight", "bearing", "temperature", "critical", "daily"]},
        {"name": "Selvi (supervisor)", "phone": "+91 98XXX XX102", "lang": "ta", "send": ["after_shift", "overnight", "leak", "critical"]},
        {"name": "Night watchman", "phone": "+91 98XXX XX103", "lang": "ta", "send": ["overnight"]},
        {"name": "Ravi (electrician)", "phone": "+91 98XXX XX104", "lang": "hi", "send": ["bearing", "temperature", "misalignment", "unbalance", "vibration", "critical"]},
    ]
    return Site(assets=assets, staff=staff, recipients=recipients, wifi_password="kaan-demo-2026")


# ---------------------------------------------------------------------- site file (JSON)
# A real site is described in a JSON file, not in code:  python run_gateway.py --site config/my_site.json

_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_KINDS = {"compressor", "pump", "fan", "blower", "hydraulic", "mixer", "conveyor", "machine"}
_ROLES = {"process", "utility", "compressor", "flexible"}
_TWIN_ONLY = ("load_frac", "idle_frac", "fixed_share")


def _hhmm(m: int) -> str:
    return f"{int(m) // 60:02d}:{int(m) % 60:02d}"


def _minutes(v) -> int:
    if isinstance(v, (int, float)):
        return int(v)
    h, m = str(v).split(":")
    return int(h) * 60 + int(m)


def _span(pair) -> tuple[int, int]:
    a, b = _minutes(pair[0]), _minutes(pair[1])
    if not 0 <= a < b <= DAY:
        raise ValueError(f"time window {pair} must run forward within one day")
    return a, b


def check_epoch(epoch: str) -> str:
    """Day 1 must be a Monday: the shift calendar counts weeks from it."""
    d = dt.date.fromisoformat(epoch)
    if d.weekday() != 0:
        monday = d - dt.timedelta(days=d.weekday())
        raise ValueError(f"epoch {epoch} is a {d:%A}; Day 1 must be a Monday (for example {monday.isoformat()})")
    return epoch


def site_to_json(site: Site, twin: bool = False) -> dict:
    """The site as a plain dictionary with times written as HH:MM."""
    t = site.tariff
    assets = []
    for a in site.assets:
        d = asdict(a)
        if not twin:
            for k in _TWIN_ONLY:
                d.pop(k)
        for k in ("node_id", "channel"):
            if d[k] is None:
                d.pop(k)
        assets.append(d)
    return {
        "id": site.id, "name": site.name, "cluster": site.cluster, "epoch": site.epoch,
        "baseline_days": site.baseline_days, "unit_name": site.unit_name,
        "work_days": [_DAYS[d] for d in site.work_days],
        "shifts": [[_hhmm(a), _hhmm(b)] for a, b in site.shifts],
        "breaks": [[_hhmm(a), _hhmm(b)] for a, b in site.breaks],
        "tariff": {"base": t.base, "peak_windows": [[_hhmm(a), _hhmm(b)] for a, b in t.peak_windows],
                   "peak_adder": t.peak_adder, "solar_window": [_hhmm(t.solar_window[0]), _hhmm(t.solar_window[1])],
                   "solar_adder": t.solar_adder, "co2_kg_per_kwh": t.co2_kg_per_kwh},
        "assets": assets,
        "staff": site.staff, "recipients": site.recipients,
        "kit_cost_rs": site.kit_cost_rs, "subscription_rs_motor_month": site.subscription_rs_motor_month,
        "gateway_url": site.gateway_url, "wifi_ssid": site.wifi_ssid, "wifi_password": site.wifi_password,
    }


def panel_channels(site: Site) -> dict[tuple[str, int], str]:
    """(panel node, CT input) -> motor id, as the site file describes the wiring."""
    out: dict[tuple[str, int], str] = {}
    nxt: dict[str, int] = {}
    for a in site.assets:
        ch = a.channel if a.channel is not None else nxt.get(a.panel, 0)
        while a.channel is None and (a.panel, ch) in out:
            ch += 1
        if (a.panel, ch) in out:
            raise ValueError(f"motors {out[(a.panel, ch)]} and {a.id} are both on {a.panel} input {ch}")
        out[(a.panel, ch)] = a.id
        nxt[a.panel] = ch + 1
    return out


def site_from_json(d: dict) -> Site:
    """Build a Site from a dictionary, checking the things that are easy to get wrong."""
    from .bearing import BEARINGS

    ids = set()
    assets = []
    known = set(Asset.__dataclass_fields__)
    for raw in d.get("assets", []):
        extra = set(raw) - known
        if extra:
            raise ValueError(f"motor {raw.get('id', '?')}: unknown field(s) {sorted(extra)}")
        a = Asset(**raw)
        if a.id in ids:
            raise ValueError(f"motor id {a.id!r} is used twice")
        ids.add(a.id)
        if a.kind not in _KINDS:
            raise ValueError(f"motor {a.id}: kind {a.kind!r} is not one of {sorted(_KINDS)}")
        if a.role not in _ROLES:
            raise ValueError(f"motor {a.id}: role {a.role!r} is not one of {sorted(_ROLES)}")
        if a.after_hours not in ("overrun", "overnight"):
            raise ValueError(f"motor {a.id}: after_hours must be 'overrun' or 'overnight'")
        if a.foundation not in ("rigid", "flexible"):
            raise ValueError(f"motor {a.id}: foundation must be 'rigid' or 'flexible'")
        if a.rated_kw <= 0 or not 0.5 < a.eff <= 1.0:
            raise ValueError(f"motor {a.id}: check rated_kw and eff")
        if a.channel is not None and not 0 <= int(a.channel) <= 5:
            raise ValueError(f"motor {a.id}: channel must be 0 to 5 (a panel node has six CT inputs)")
        if a.ct_amps <= 0:
            raise ValueError(f"motor {a.id}: ct_amps must be the CT's primary rating in amps")
        if a.critical and a.bearing not in BEARINGS:
            raise ValueError(f"motor {a.id}: bearing {a.bearing!r} is not in kaan/bearing.py; add its geometry there")
        assets.append(a)
    if not assets:
        raise ValueError("the site file lists no motors")
    tr = d.get("tariff", {})
    tariff = Tariff(base=float(tr.get("base", 8.0)),
                    peak_windows=[_span(p) for p in tr.get("peak_windows", [["18:00", "22:00"]])],
                    peak_adder=float(tr.get("peak_adder", 1.875)),
                    solar_window=_span(tr.get("solar_window", ["09:00", "17:00"])),
                    solar_adder=float(tr.get("solar_adder", 0.0)),
                    co2_kg_per_kwh=float(tr.get("co2_kg_per_kwh", 0.710)))
    work = [_DAYS.index(x) if isinstance(x, str) else int(x) for x in d.get("work_days", _DAYS[:6])]
    return Site(id=d.get("id", "site"), name=d.get("name", "Site"), cluster=d.get("cluster", ""),
                epoch=check_epoch(d.get("epoch", "2026-11-02")), baseline_days=int(d.get("baseline_days", 14)),
                shifts=[_span(p) for p in d["shifts"]], breaks=[_span(p) for p in d.get("breaks", [])],
                work_days=work, tariff=tariff, assets=assets, unit_name=d.get("unit_name", "units"),
                staff=list(d.get("staff", [])), recipients=list(d.get("recipients", [])),
                kit_cost_rs=float(d.get("kit_cost_rs", 80000.0)),
                subscription_rs_motor_month=float(d.get("subscription_rs_motor_month", 300.0)),
                gateway_url=str(d.get("gateway_url", "http://192.168.4.1:8000")).rstrip("/"),
                wifi_ssid=str(d.get("wifi_ssid", "KAAN-GATEWAY")), wifi_password=str(d.get("wifi_password", "")))


def load_site(path: str) -> Site:
    import json
    with open(path, encoding="utf-8") as fh:
        return site_from_json(json.load(fh))


def save_site(site: Site, path: str, twin: bool = False) -> None:
    import json
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(site_to_json(site, twin), fh, indent=2)
        fh.write("\n")
