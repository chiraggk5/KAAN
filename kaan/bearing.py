"""Bearing defect frequencies and ISO 20816-3 vibration severity zones.

These are the "physics rules" the gateway can apply from day one, with no
training data: they come from bearing geometry and from a published standard.
"""
from __future__ import annotations

import math

# (number of rolling elements, ball diameter mm, pitch diameter mm, contact angle deg)
# Typical catalogue geometry for common deep-groove motor bearings. Geometry
# varies slightly between makers - confirm against the maker's catalogue at
# install time (the defect *orders* move by ~1-2 %, inside the search band).
BEARINGS: dict[str, tuple[int, float, float, float]] = {
    "6205": (9, 7.938, 39.04, 0.0),
    "6206": (9, 9.525, 46.00, 0.0),
    "6208": (9, 11.906, 60.00, 0.0),
    "6308": (8, 15.081, 65.00, 0.0),
    "6309": (8, 17.462, 72.50, 0.0),
    "6311": (8, 20.638, 87.50, 0.0),
    "6312": (8, 22.225, 95.00, 0.0),
}


def defect_orders(n_balls: int, d_ball: float, d_pitch: float, contact_deg: float = 0.0) -> dict[str, float]:
    """Defect frequencies as multiples ("orders") of shaft speed.

    BPFO  ball-pass frequency, outer race
    BPFI  ball-pass frequency, inner race
    BSF   ball spin frequency
    FTF   fundamental train (cage) frequency
    """
    r = (d_ball / d_pitch) * math.cos(math.radians(contact_deg))
    return {
        "bpfo": 0.5 * n_balls * (1.0 - r),
        "bpfi": 0.5 * n_balls * (1.0 + r),
        "bsf": 0.5 * (d_pitch / d_ball) * (1.0 - r * r),
        "ftf": 0.5 * (1.0 - r),
    }


def orders_for(bearing: str) -> dict[str, float]:
    if bearing not in BEARINGS:
        raise KeyError(f"unknown bearing {bearing!r}; add its geometry to kaan.bearing.BEARINGS")
    return defect_orders(*BEARINGS[bearing])


# ISO 20816-3:2022 (industrial machines, non-rotating parts), broadband velocity
# 10-1000 Hz, mm/s RMS. Upper boundary of zone A, B and C.
#   Group 1: rated power above 300 kW      Group 2: 15 kW to 300 kW
# Motors below 15 kW are outside the scope of part 3; for those we fall back to
# the long-standing ISO 10816-1 Class I limits and say so in the alert.
_ZONE_LIMITS = {
    ("group1", "rigid"): (2.3, 4.5, 7.1),
    ("group1", "flexible"): (3.5, 7.1, 11.0),
    ("group2", "rigid"): (1.4, 2.8, 4.5),
    ("group2", "flexible"): (2.3, 4.5, 7.1),
    ("small", "rigid"): (0.71, 1.8, 4.5),
    ("small", "flexible"): (0.71, 1.8, 4.5),
}


def machine_group(rated_kw: float) -> str:
    if rated_kw > 300:
        return "group1"
    if rated_kw >= 15:
        return "group2"
    return "small"


def zone_limits(rated_kw: float, foundation: str = "rigid") -> tuple[float, float, float]:
    return _ZONE_LIMITS[(machine_group(rated_kw), foundation)]


def iso_zone(vel_rms_mm_s: float, rated_kw: float, foundation: str = "rigid") -> str:
    """Return 'A' (new), 'B' (acceptable), 'C' (plan maintenance) or 'D' (damaging)."""
    a, b, c = zone_limits(rated_kw, foundation)
    if vel_rms_mm_s <= a:
        return "A"
    if vel_rms_mm_s <= b:
        return "B"
    if vel_rms_mm_s <= c:
        return "C"
    return "D"


def zone_standard(rated_kw: float) -> str:
    return "ISO 10816-1 Class I" if machine_group(rated_kw) == "small" else "ISO 20816-3"
