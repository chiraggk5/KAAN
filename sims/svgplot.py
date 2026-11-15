"""Tiny dependency-free SVG chart helpers for the simulation reports."""
from __future__ import annotations

import math

INK, MUTED, GRID = "#16202a", "#5b6875", "#dfe5ea"
GREEN, AMBER = "#1f8a4c", "#c47a12"


def _esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def line_chart(path: str, title: str, series: list[dict], x_label: str, y_label: str,
               x_log: bool = False, y_max: float | None = None, x_ticks: list[float] | None = None,
               note: str = "", width: int = 760, height: int = 420) -> None:
    """series: [{name, x: [...], y: [...], color, dash(bool)}]"""
    ml, mr, mt, mb = 64, 24, 56, 78
    pw, ph = width - ml - mr, height - mt - mb
    xs = [v for s in series for v in s["x"]]
    ys = [v for s in series for v in s["y"]]
    fx = (lambda v: math.log10(v)) if x_log else (lambda v: v)
    x0, x1 = fx(min(xs)), fx(max(xs))
    y0, y1 = 0.0, (y_max if y_max is not None else max(ys) * 1.1 or 1.0)
    px = lambda v: ml + (fx(v) - x0) / (x1 - x0) * pw
    py = lambda v: mt + ph - (v - y0) / (y1 - y0) * ph
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial, sans-serif">',
         f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
         f'<text x="{ml}" y="28" font-size="17" font-weight="600" fill="{INK}">{_esc(title)}</text>']
    for i in range(6):
        v = y0 + (y1 - y0) * i / 5
        o.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{GRID}"/>')
        o.append(f'<text x="{ml - 8}" y="{py(v) + 4:.1f}" font-size="12" text-anchor="end" fill="{MUTED}">{v:g}</text>')
    for v in (x_ticks or sorted(set(xs))):
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{mt + ph}" y2="{mt + ph + 5}" stroke="{MUTED}"/>')
        o.append(f'<text x="{px(v):.1f}" y="{mt + ph + 20}" font-size="12" text-anchor="middle" fill="{MUTED}">{v:g}</text>')
    o.append(f'<text x="{ml + pw / 2}" y="{mt + ph + 42}" font-size="13" text-anchor="middle" fill="{INK}">{_esc(x_label)}</text>')
    o.append(f'<text x="16" y="{mt + ph / 2}" font-size="13" text-anchor="middle" fill="{INK}" transform="rotate(-90 16 {mt + ph / 2})">{_esc(y_label)}</text>')
    lx = ml + 8
    for s in series:
        pts = " ".join(f"{px(a):.1f},{py(b):.1f}" for a, b in zip(s["x"], s["y"]))
        dash = ' stroke-dasharray="7 5"' if s.get("dash") else ""
        o.append(f'<polyline points="{pts}" fill="none" stroke="{s["color"]}" stroke-width="2.5"{dash}/>')
        for a, b in zip(s["x"], s["y"]):
            o.append(f'<circle cx="{px(a):.1f}" cy="{py(b):.1f}" r="3.5" fill="{s["color"]}"/>')
        o.append(f'<line x1="{lx}" x2="{lx + 26}" y1="44" y2="44" stroke="{s["color"]}" stroke-width="2.5"{dash}/>')
        o.append(f'<text x="{lx + 32}" y="48" font-size="12.5" fill="{INK}">{_esc(s["name"])}</text>')
        lx += 46 + 7.2 * len(s["name"])
    if note:
        o.append(f'<text x="{ml}" y="{height - 12}" font-size="11.5" fill="{MUTED}">{_esc(note)}</text>')
    o.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(o))


def bar_chart(path: str, title: str, groups: list[dict], y_label: str, note: str = "",
              width: int = 760, height: int = 420) -> None:
    """groups: [{label, bars: [{name, value, color}]}] - grouped vertical bars, linear axis."""
    ml, mr, mt, mb = 64, 24, 56, 78
    pw, ph = width - ml - mr, height - mt - mb
    vmax = max(b["value"] for g in groups for b in g["bars"]) * 1.15 or 1.0
    py = lambda v: mt + ph - v / vmax * ph
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial, sans-serif">',
         f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
         f'<text x="{ml}" y="28" font-size="17" font-weight="600" fill="{INK}">{_esc(title)}</text>']
    for i in range(6):
        v = vmax * i / 5
        o.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{GRID}"/>')
        o.append(f'<text x="{ml - 8}" y="{py(v) + 4:.1f}" font-size="12" text-anchor="end" fill="{MUTED}">{v:.0f}</text>')
    gw = pw / len(groups)
    seen = {}
    for gi, g in enumerate(groups):
        bw = min(90.0, gw * 0.7 / len(g["bars"]))
        start = ml + gi * gw + (gw - bw * len(g["bars"])) / 2
        for bi, b in enumerate(g["bars"]):
            x = start + bi * bw
            o.append(f'<rect x="{x + 3:.1f}" y="{py(b["value"]):.1f}" width="{bw - 6:.1f}" height="{mt + ph - py(b["value"]):.1f}" fill="{b["color"]}" rx="3"/>')
            o.append(f'<text x="{x + bw / 2:.1f}" y="{py(b["value"]) - 6:.1f}" font-size="12.5" font-weight="600" text-anchor="middle" fill="{INK}">{b["value"]:.1f}%</text>')
            seen[b["name"]] = b["color"]
        o.append(f'<text x="{ml + gi * gw + gw / 2:.1f}" y="{mt + ph + 20}" font-size="12.5" text-anchor="middle" fill="{INK}">{_esc(g["label"])}</text>')
    lx = ml + 8
    for name, color in seen.items():
        o.append(f'<rect x="{lx}" y="38" width="14" height="12" fill="{color}" rx="2"/>')
        o.append(f'<text x="{lx + 20}" y="48" font-size="12.5" fill="{INK}">{_esc(name)}</text>')
        lx += 34 + 7.2 * len(name)
    o.append(f'<text x="16" y="{mt + ph / 2}" font-size="13" text-anchor="middle" fill="{INK}" transform="rotate(-90 16 {mt + ph / 2})">{_esc(y_label)}</text>')
    if note:
        o.append(f'<text x="{ml}" y="{height - 12}" font-size="11.5" fill="{MUTED}">{_esc(note)}</text>')
    o.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(o))
