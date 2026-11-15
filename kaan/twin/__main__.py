"""Run the plant twin against a gateway over HTTP: the same wire protocol the real nodes use.

    python run_gateway.py                                  (in one terminal)
    python -m kaan.twin --gateway http://localhost:8000 --days 3
"""
from __future__ import annotations

import argparse
import time

from ..site import DAY, default_site
from .plant import PlantTwin
from .runner import HttpLink, Runner
from .staff import Staff


def main() -> None:
    ap = argparse.ArgumentParser(description="KAAN plant twin over HTTP")
    ap.add_argument("--gateway", default="http://localhost:8000")
    ap.add_argument("--days", type=float, default=2.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--adoption", type=float, default=0.75)
    ap.add_argument("--no-health", action="store_true")
    args = ap.parse_args()
    site = default_site()
    twin = PlantTwin(site, seed=args.seed, health=not args.no_health)
    link = HttpLink(args.gateway, [a.id for a in site.assets])
    runner = Runner(twin, link, Staff(twin, link, adoption=args.adoption, leak_target=0.18, seed=args.seed))
    end, t0 = int(args.days * DAY), time.time()
    while twin.t < end:
        runner.step_minute()
        if twin.t % 360 == 0:
            print(f"day {twin.t // DAY + 1} {twin.t % DAY // 60:02d}:00 sent  ({time.time() - t0:.0f} s)")
    print("done")


if __name__ == "__main__":
    main()
