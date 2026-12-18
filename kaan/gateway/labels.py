"""Printable QR labels: one for each motor, one to put the gateway on every phone.

A technician standing at a motor should not have to find it in a list. The label on the motor
(or its starter) opens that motor's page: what it draws now, its health, its open alerts and the
step-by-step fix. The first card joins a phone to the gateway's Wi-Fi and opens the dashboard.
Laminate, or print on polyester label stock: shop floors are oily and hot.
"""
from __future__ import annotations

from html import escape as esc

from .. import qr
from ..site import Site, panel_channels


def _wifi(s: str) -> str:
    """Escape a Wi-Fi QR field: backslash, semicolon, comma, colon and quote get a backslash."""
    special = {"\\", ";", ",", ":", '"'}
    return "".join("\\" + c if c in special else c for c in s)


def page(site: Site, base: str | None = None) -> str:
    base = (base or site.gateway_url).rstrip("/")
    ch = {aid: k for k, aid in panel_channels(site).items()}
    nodes, n = {}, 0
    for x in site.assets:
        if x.critical:
            nodes[x.id] = x.node_id or 101 + n
            n += 1
    cards = []
    if site.wifi_password:
        join = qr.svg(f"WIFI:T:WPA;S:{_wifi(site.wifi_ssid)};P:{_wifi(site.wifi_password)};;", px=3)
        cards.append(f"""<div class="lab join"><div class="band"><b>KAAN</b><span>Join, then open</span></div>
          <div class="two"><figure>{join}<figcaption>1. Scan to join Wi-Fi<br><b>{esc(site.wifi_ssid)}</b></figcaption></figure>
          <figure>{qr.svg(base + "/", px=3)}<figcaption>2. Scan to open<br><b>{esc(base.split('//')[-1])}</b></figcaption></figure></div>
          <p>No internet needed. Works only inside the factory.</p></div>""")
    for x in site.assets:
        k = ch.get(x.id)
        meta = [f"{x.rated_kw:g} kW", f"{k[0]} input {k[1]}" if k else x.panel]
        if x.id in nodes:
            meta.append(f"health node {nodes[x.id]}")
        cards.append(f"""<div class="lab"><div class="band{' crit' if x.critical else ''}"><b>{esc(x.id)}</b><span>{esc(x.name)}</span></div>
          <div class="body">{qr.svg(f"{base}/m/{x.id}", px=3)}
          <div><p class="loc">{esc(x.location or '')}</p><p class="meta">{esc(' · '.join(meta))}</p>
          <p class="how">Scan: what it draws now, its health, and how to fix any alert.</p></div></div></div>""")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>KAAN motor labels</title><link rel="stylesheet" href="/style.css"><style>
body {{ background: #dfe1da; padding: 0; }}
.bar {{ max-width: 210mm; margin: 14px auto; display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 0 4px; }}
.sheet {{ width: 210mm; margin: 0 auto 20px; background: #fff; padding: 8mm; display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; }}
.lab {{ border: 0.4mm solid #22303a; border-radius: 2mm; overflow: hidden; break-inside: avoid; height: 52mm; display: flex; flex-direction: column; }}
.band {{ background: #22303a; color: #fff; padding: 1.5mm 3mm; display: flex; align-items: baseline; gap: 2.5mm; }}
.band.crit {{ background: #8e1c1c; }}
.band b {{ font-family: var(--display); font-size: 9mm; line-height: 1; }}
.band span {{ font-size: 3.2mm; line-height: 1.15; }}
.body {{ display: flex; gap: 2mm; padding: 1.5mm 2mm; align-items: center; flex: 1; }}
.body svg {{ width: 30mm; height: 30mm; flex: none; }}
.loc {{ font-weight: 600; font-size: 3.4mm; line-height: 1.2; }}
.meta {{ font-size: 2.9mm; color: #5d6a72; margin-top: 1mm; line-height: 1.25; }}
.how {{ font-size: 2.8mm; margin-top: 1.5mm; line-height: 1.25; }}
.join .two {{ display: flex; justify-content: space-around; padding: 1mm; }}
.join figure {{ margin: 0; text-align: center; font-size: 2.6mm; line-height: 1.2; }}
.join svg {{ width: 24mm; height: 24mm; }}
.join p {{ font-size: 2.6mm; text-align: center; color: #5d6a72; }}
@media print {{ body {{ background: #fff; }} .bar {{ display: none; }} .sheet {{ margin: 0; padding: 6mm; width: auto; }} @page {{ size: A4; margin: 0; }} }}
</style></head><body>
<div class="bar"><a class="link" href="/">Back to the dashboard</a><span class="note">Red band: critical motor with a health node. QR codes open {esc(base)}.</span>
<button class="btn" onclick="window.print()">Print</button></div>
<div class="sheet">{''.join(cards)}</div></body></html>"""
