"""Forward health packets from the LoRa receiver on a USB serial port to the gateway.

    python tools/lora_bridge.py COM5 [http://localhost:8000]

The receiver (firmware/lora_receiver) prints one line per packet:
    KAAN <90 hex characters> <rssi> <snr>
Needs pyserial (pip install pyserial). Not yet run against hardware.
"""
from __future__ import annotations

import json
import sys
import urllib.request


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        import serial
    except ImportError:
        sys.exit("pyserial is not installed: pip install pyserial")
    port = sys.argv[1]
    base = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000").rstrip("/")
    with serial.Serial(port, 115200, timeout=5) as ser:
        print(f"listening on {port}, forwarding to {base}/ingest/health")
        while True:
            line = ser.readline().decode("ascii", "replace").strip()
            parts = line.split()
            if len(parts) < 2 or parts[0] != "KAAN" or len(parts[1]) != 90:
                continue
            req = urllib.request.Request(base + "/ingest/health", data=json.dumps({"packet": parts[1]}).encode(),
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    print(line, "->", r.read().decode())
            except Exception as exc:              # keep listening if the gateway is restarting
                print(line, "-> not delivered:", exc)


if __name__ == "__main__":
    main()
