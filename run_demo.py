"""Start the KAAN gateway with the 15-motor plant twin attached.

    python run_demo.py            dashboard on http://localhost:8000, Modbus TCP on port 5020

The twin stands in for the hardware and the people; the gateway is the real software.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import webbrowser

from kaan.gateway import opcua_server
from kaan.gateway.api import GatewayServer
from kaan.gateway.db import DB
from kaan.gateway.engine import Engine
from kaan.gateway.modbus import ModbusServer
from kaan.site import DAY, default_site, load_site
from kaan.twin.plant import PlantTwin
from kaan.twin.runner import DirectLink, LiveSim, Runner
from kaan.twin.staff import Staff
from kaan.twin.wiring import Wiring
from kaan.gateway.notify import Notifier


def main() -> None:
    ap = argparse.ArgumentParser(description="KAAN prototype: gateway + plant twin")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)), help="web port (default: $PORT, else 8000)")
    ap.add_argument("--modbus-port", type=int, default=5020)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--speed", type=float, default=60.0, help="simulated minutes per real second")
    ap.add_argument("--adoption", type=float, default=0.75, help="share of switch-off alerts the staff act on")
    ap.add_argument("--no-story", action="store_true", help="do not seed the W1 bearing fault and the G1 extra draw")
    ap.add_argument("--opcua", action="store_true", help="also serve OPC UA on port 4840 (needs: pip install asyncua)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the dashboard in a browser")
    ap.add_argument("--site", help="site file (JSON) to simulate instead of the built-in demo site")
    # for a hosted demo that runs unattended
    ap.add_argument("--fresh", action="store_true", help="start from an empty database (drops data/kaan.db)")
    ap.add_argument("--start-day", type=int, default=0, help="run the simulation ahead to this day before visitors arrive")
    ap.add_argument("--max-day", type=int, default=0,
                    help="stop when the simulation passes this day, so the host restarts it fresh (0 = never)")
    args = ap.parse_args()

    site = load_site(args.site) if args.site else default_site()
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "kaan.db")
    if args.fresh:
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(db_path + suffix):
                os.remove(db_path + suffix)
    db = DB(db_path)
    eng = Engine(site, db=db)
    twin = PlantTwin(site, seed=args.seed, health=True)
    link = DirectLink(eng)
    staff = Staff(twin, link, adoption=args.adoption, leak_target=0.18, seed=args.seed)
    runner = Runner(twin, link, staff, wiring=Wiring(site, seed=args.seed))
    if not args.no_story and {"W1", "G1"} <= set(twin.idx):
        # things that go wrong in the demo factory after the baseline, so there is something to hear
        runner.at(15 * DAY + 8 * 60, lambda: twin.inject_bearing_fault("W1", "outer", 0.04))    # Day 16, 08:00
        runner.at(17 * DAY + 9 * 60, lambda: twin.set_extra_draw("G1", 1.12))                   # Day 18, 09:00
    live = LiveSim(runner, speed=args.speed, lock=eng.lock)
    if args.start_day > 1:
        live.jump_to = (args.start_day - 1) * DAY + 10 * 60          # that day, 10:00, mid-shift
    mb = ModbusServer(eng, port=args.modbus_port)
    mb.start()
    opc = {"enabled": False}
    if args.opcua:
        if opcua_server.available():
            srv = opcua_server.OpcUaServer(eng)
            srv.start()
            opc = {"enabled": True, "endpoint": f"opc.tcp://localhost:{srv.port}/kaan/"}
        else:
            print("OPC UA not started: the asyncua package is not installed (pip install asyncua)")
    http = GatewayServer(eng, port=args.port, live=live, modbus_port=args.modbus_port, opcua=opc)
    http.notifier = Notifier(eng)                 # no modem in the demo: messages are recorded, not sent
    http.notifier.start(every_s=0.5)
    http.start()
    live.start()
    url = f"http://localhost:{args.port}/"
    print(f"KAAN dashboard  {url}   Modbus TCP :{args.modbus_port}"
          + (f"   OPC UA {opc['endpoint']}" if opc["enabled"] else "") + "   Ctrl+C to stop")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
            if live.error:
                print(live.error)
                break
            if args.max_day and twin.t > args.max_day * DAY:
                print(f"Simulation passed day {args.max_day}; stopping so the host restarts it fresh.", flush=True)
                sys.exit(3)                       # the finally below stops the simulation and closes the database
    except KeyboardInterrupt:
        pass
    finally:
        live.stop()
        db.close()


if __name__ == "__main__":
    main()
