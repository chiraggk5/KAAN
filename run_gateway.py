"""Start the KAAN gateway on its own: for the bench rig and the field week.

    python run_gateway.py --site config/my_site.json

No simulator. The gateway waits for real nodes:
  panel energy node  ->  POST /ingest/energy
  LoRa receiver      ->  tools/lora_bridge.py  ->  POST /ingest/health
  production counts  ->  POST /ingest/production

The gateway saves what it has learned every minute (data/kaan_site.state) and picks up from there
after a restart or a power cut, so the baseline and the ledger survive. Use --fresh to start a new
baseline, for example after changing the site file.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

from kaan.gateway import opcua_server
from kaan.gateway.api import GatewayServer
from kaan.gateway.db import DB
from kaan.gateway.engine import Engine
from kaan.gateway.clock import ClockGuard
from kaan.gateway.modbus import ModbusServer
from kaan.gateway.notify import Notifier, SerialModem
from kaan.site import check_epoch, default_site, load_site

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    ap = argparse.ArgumentParser(description="KAAN site gateway (no simulator)")
    ap.add_argument("--site", help="site file (JSON); see config/site.example.json. Default: the demo site")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--modbus-port", type=int, default=5020, help="502 is the standard port; it may need admin rights")
    ap.add_argument("--epoch", help="Day 1 of the baseline, a Monday, as YYYY-MM-DD (overrides the site file)")
    ap.add_argument("--opcua", action="store_true", help="also serve OPC UA on port 4840 (needs: pip install asyncua)")
    ap.add_argument("--modem", help="serial port of a GSM modem for text-message alerts, e.g. /dev/ttyUSB0 or COM5 (needs pyserial)")
    ap.add_argument("--fresh", action="store_true", help="discard saved state and start a new baseline")
    ap.add_argument("--data", default=os.path.join(HERE, "data"), help="folder for the database and the state file")
    args = ap.parse_args()

    try:
        site = load_site(args.site) if args.site else default_site()
        if args.epoch:
            site.epoch = check_epoch(args.epoch)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"site file problem: {exc}")

    db_path = os.path.join(args.data, "kaan_site.db")
    state_path = os.path.join(args.data, "kaan_site.state")
    eng = None
    if os.path.isfile(state_path) and not args.fresh:
        try:
            eng = Engine.load_state(state_path, db=DB(db_path, fresh=False))
        except Exception as exc:
            sys.exit(f"could not resume from {state_path}: {exc}\nStart again with --fresh to begin a new baseline.")
        if eng.site.id != site.id:
            sys.exit(f"saved state belongs to site {eng.site.id!r}, not {site.id!r}. Use --fresh to start a new baseline.")
        print(f"resumed {eng.site.name}: {eng.site.label(max(eng.t, 0))}, {len(eng.ledger.rows)} ledger rows, "
              f"{'baseline running' if eng.baseline is None else 'baseline done'}")
    if eng is None:
        eng = Engine(site, db=DB(db_path, fresh=True))
        print(f"new baseline for {site.name}: Day 1 is {site.epoch}, {len(site.assets)} motors")

    ModbusServer(eng, port=args.modbus_port).start()
    opc = {"enabled": False}
    if args.opcua:
        if opcua_server.available():
            srv = opcua_server.OpcUaServer(eng)
            srv.start()
            opc = {"enabled": True, "endpoint": f"opc.tcp://localhost:{srv.port}/kaan/"}
        else:
            print("OPC UA not started: the asyncua package is not installed (pip install asyncua)")
    http = GatewayServer(eng, port=args.port, modbus_port=args.modbus_port, opcua=opc, site_path=args.site)
    http.clock = ClockGuard()
    st = http.clock.status(eng)
    if not st["ok"]:
        print("CLOCK WARNING:", st["message"])
    modem = None
    if args.modem:
        try:
            modem = SerialModem(args.modem)
        except Exception as exc:                  # no modem, no pyserial, wrong port: run without texts
            print(f"text messages off: {exc}")
    http.notifier = Notifier(eng, modem)
    http.notifier.start()
    http.start()
    print(f"KAAN gateway  http://localhost:{args.port}/   Modbus TCP :{args.modbus_port}   waiting for nodes   Ctrl+C to stop")
    try:
        while True:
            time.sleep(60)
            eng.db.flush()
            eng.save_state(state_path)
    except KeyboardInterrupt:
        pass
    finally:
        http.assembler.flush()
        eng.save_state(state_path)
        eng.db.close()
        print("state saved")


if __name__ == "__main__":
    main()
