# KAAN prototype

KAAN (Kilowatt-Aware Asset Network) is a retrofit kit that shows a small factory which motors
waste energy, warns early when a critical motor starts to fail, and proves every saving with
metered data. This folder is the working prototype behind the Yuva Yodha 2026 deck.

**What runs today, on a laptop, with no hardware**

- the **site gateway** software: rules, per-motor anomaly score, the savings ledger, the phone
  dashboard, a read-only Modbus TCP server and an optional OPC UA server
- a **plant twin**: a simulated 15-motor factory (176.5 kW connected) that sends the gateway exactly
  what the real nodes will send, and stands in for the people who act on alerts
- **both simulations** from the deck, rebuilt and run through this code, plus the impact model and a
  battery-life projection
- the **health-node signal processing in C**, compiled on a PC and checked against the Python reference
- a **verification report** an auditor or lender can print, and a standalone script that re-checks
  the ledger without trusting the gateway

**What still needs the bench rig**

- the three firmware sketches in `firmware/` (health node, panel node, LoRa receiver) are written
  and parse cleanly against stand-in library headers, but have **not been built with the real
  libraries or flashed**
- every number here comes from synthetic signals and a simulated factory, not from a real motor

## Run it

Needs Python 3.11+ with `numpy` and `scipy`. Nothing else, and no internet.

```bash
python run_demo.py
```

The web app opens at http://localhost:8000. On the first visit it asks who you are (owner, shift
supervisor, technician, installer or auditor) and opens on that person's page; switch at any time from the
avatar menu. The yellow **Demo factory** button at the bottom left is the simulator: it is the factory, not
part of KAAN, and a real gateway has no such button.

A five-minute walk through the story in the deck:

1. **Day 1.** Open *Motors*. Dust-collector blower B1 already has an alert: vibration in zone C with
   most of it at twice running speed. No training data was needed; that is ISO 20816-3 and physics.
2. Open **Demo factory** and press **Go to day 15**. About 20 seconds later the two-week baseline is
   done. *Overview* now shows the itemised "bill": which motors ran with nothing to do, in rupees.
3. Set the speed to **1 h/s** and watch *Alerts*. Motors left on in a break raise an alert after three
   readings in a row. The simulated staff act on 75% of them (the slider). Press **Done, switched
   off** yourself on one: the saving is credited only after the meter also sees the motor stop.
4. **Day 16.** A small outer-race fault is seeded on cooling pump W1. Within about two hours KAAN
   raises "early bearing wear" while overall vibration is still in zone B.
5. **Day 18.** Shot blast G1 starts drawing 12% more. Three hours later KAAN says so, with the
   rupee cost per week.
6. Press **+1 week** a couple of times. *Savings ledger* shows one hash-chained row per verified
   saving and the leak repair and alignment fix measured before and after; *Reports* has the weekly report.
7. *Integrations* shows the live Modbus registers and OPC UA, *Upgrade leads* the motors worth a drive for a
   Schneider partner, and *Evidence* both simulations.

Switch the language (EN / हिं / த) from the avatar menu at any point: alerts and fix cards follow.
Press **Ctrl K** (or **/**) anywhere to search motors, alerts, pages and actions.

### The web app

One app for everyone, on a laptop or a phone: a sidebar on a PC, a bottom bar on a phone, light and dark themes,
English, Hindi and Tamil. It is plain HTML, CSS and JavaScript served by the gateway, with no CDN or web fonts,
so it works on the gateway's own Wi-Fi with no internet.

| Group | Page | What it is for |
| --- | --- | --- |
| Operate | Overview | Plant power, waste, verified savings, payback, where the money leaked, today's actions |
| | Motors | Every motor as a card or a table, with filters and search; each motor has power, health, alert history and details |
| | Alerts | What is wrong, what it costs and what to do with your hands; **Done** credits the saving once the meter agrees |
| | Shop floor | The supervisor's view: what to do now, what is running idle, the lock-up check at closing time |
| Prove | Savings ledger | The hash-chained ledger with search, the chain check and a CSV download |
| | Reports | The weekly report against the baseline, with a link to the printable verification report |
| | Upgrade leads | Motors worth a drive or a better motor, for a Schneider partner |
| Install and devices | Installation | The electrician's checks, switch test, swap and sign-off (below) |
| | Devices | Panel nodes, health nodes, signal, battery and the gateway clock |
| System | Text messages, Integrations, Evidence, Settings | The SMS outbox and contacts, Modbus and OPC UA, the simulations, and preferences |

Each workspace opens on its own home page: the owner on *Overview*, the shift supervisor on *Shop floor*, the
technician on *Alerts*, the installer on *Installation* and the auditor on *Savings ledger*.
The first dashboard is kept at http://localhost:8000/classic, because the Phase 2 screenshots were taken from it.

### Pages for each person

Four more pages stand on their own, for one person each:

| Page | For | What it does |
| --- | --- | --- |
| http://localhost:8000/setup | The electrician installing the kit (also in the app as *Installation*) | One row per panel input with a lamp, the live readings and, when something is wrong, the fix: CT reversed, CT on the wrong phase, no voltage, voltage tapped phase to phase, CT too small or too big for the motor, more power than the nameplate. A **switch test** lists every input that turned on or off in the last 6 minutes, so switching one motor at the starter proves which input it is on; **Swap** fixes a crossed cable in software. Health nodes show signal strength and whether the node is loose. **Sign off** is refused while any fault is open. The demo strip seeds install mistakes to try it. |
| http://localhost:8000/commission | The installer's customer | The printable commissioning certificate, with a fingerprint of the signed-off wiring |
| http://localhost:8000/labels | The technician | An A4 sheet of motor labels to print and stick on each motor: ID, location, panel input, and a QR code that opens that motor's page on a phone. The first card has a QR code to join the gateway's Wi-Fi. |
| http://localhost:8000/floor | The shift supervisor | A wall screen in large type and three languages: what to do now, plant kW, today's waste and verified savings. It chimes (and can read out) new alerts. Around closing time it lists what is still running, or says it is safe to lock up. |

The owner's *Overview* has a payback card (spent against saved, and the month it pays off) and a button that
writes the week's result as a message to forward. Alerts and a daily summary can also go out as text messages;
see *Text messages* in the app, which shows the outbox.

Other entry points:

```bash
python -m unittest discover -s tests -v      # 37 tests, about 25 seconds
python -m sims.sim_a_bearing                 # simulation A, about 30 seconds
python -m sims.sim_b_factories               # simulation B, 2 to 5 minutes on 16 cores
python -m sims.impact_model                  # the slide-10 arithmetic
python -m sims.battery_model                 # health-node battery projection
python firmware/host_test/run_host_test.py   # firmware DSP against the Python reference (needs gcc)
python firmware/host_test/check_sketches.py  # syntax-check the three sketches (needs g++)
python tools/verify_ledger.py ledger.csv     # an auditor's independent check of a downloaded ledger
python tools/modbus_read.py                  # read the running gateway like a SCADA would
python tools/capture_screenshots.py          # retake every screenshot in submission/screenshots (needs Chrome or Edge)
python tools/render_page.py submission/src/deck.html submission/KAAN_Phase2_deck.pdf   # rebuild the deck or the diagram
python run_demo.py --opcua                   # also serve OPC UA (needs: pip install asyncua)
python run_gateway.py --site config/site.example.json   # the gateway alone, waiting for real nodes
python run_gateway.py --site config/site.example.json --modem COM5   # ... and send alert texts through a GSM/4G modem (needs: pip install pyserial)
python -m kaan.twin --gateway http://localhost:8000   # the twin over HTTP, the real wire protocol
```

### Host the demo online

The `Dockerfile` runs the same demo on any container host. It serves on `$PORT`, opens on day 22 with savings
already proven, runs at one simulated minute per second, and exits after day 60 so the host restarts it fresh.

- **Render** (free): in the Render dashboard, *New > Blueprint*, pick this repo. `render.yaml` sets it up. The
  free plan sleeps after 15 idle minutes, and its small CPU share makes the first boot take a few minutes.
- **Fly.io**: `flyctl launch --copy-config --no-deploy`, then `flyctl deploy`. `fly.toml` sets it up.

Everyone who opens a hosted demo shares the one simulated factory, including its *Demo factory* controls.

## What is in the folder

| Path | What it is |
| --- | --- |
| `kaan/dsp.py`, `kaan/bearing.py`, `kaan/packet.py` | Health-node feature extraction, bearing and ISO physics, the 45-byte LoRa packet |
| `kaan/signals.py` | Synthetic vibration and the two accelerometer models (IIS3DWB, MPU6050) |
| `kaan/site.py` | Site, motors, tariff and shift calendar |
| `kaan/gateway/engine.py` | The rules, the anomaly score and the crediting logic |
| `kaan/gateway/ledger.py`, `db.py` | The hash-chained M&V ledger and the SQLite store (the deck's data model) |
| `kaan/gateway/api.py`, `views.py`, `i18n.py` | Node ingest, dashboard API, alerts in three languages |
| `kaan/gateway/modbus.py`, `opcua_server.py` | Read-only Modbus TCP and OPC UA |
| `kaan/twin/` | The simulated factory, its habits and its staff |
| `web/app/` | The web app: `index.html` (the shell), `app.css` (design system), `core.js` (helpers, charts, dialogs), `pages.js` and `install.js` (the pages), `boot.js` (navigation, search, demo panel) |
| `web/index.html`, `app.js`, `style.css` | The first dashboard, now at `/classic` |
| `sims/` | Simulations A and B, impact model, battery model; results in `sims/results/` |
| `firmware/common/` | The C port of the feature extraction and the packet (tested on a PC) |
| `web/report.html` | The printable savings verification report |
| `config/site.example.json` | A site described as a file: motors, shifts, breaks, tariff |
| `firmware/health_node`, `panel_node`, `lora_receiver` | PlatformIO sketches, not yet built with the real libraries or flashed |
| `firmware/host_test/` | PC checks: the C port against Python, and a syntax check of the sketches against stub headers |
| `kaan/gateway/commission.py`, `kaan/twin/wiring.py` | Installer checks and sign-off; the twin's wiring, where install mistakes can be seeded |
| `kaan/gateway/labels.py`, `kaan/qr.py` | The motor label sheet and the QR encoder behind it (no library) |
| `kaan/gateway/notify.py`, `clock.py` | Alert text messages with rate limits; the gateway clock check |
| `web/setup.html`, `commission.html`, `floor.html` | Installer page, commissioning certificate, shop-floor wall screen |
| `docs/HARDWARE_REVIEW.md` | What the hardware must change before a real factory, with costs |
| `tests/`, `tools/` | Tests; ledger verifier; Modbus reader; LoRa serial bridge |

## How the gateway decides

**Energy, from one kW and power-factor reading per motor per minute**

| Rule | What it looks for | Credit when acted on |
| --- | --- | --- |
| Left on in a break | motor on while the shift calendar says break | metered draw x minutes to the end of the break |
| Left on after the shift | process motor on after the last shift | metered draw x the mean remaining run time of this site's own baseline overruns |
| Left on overnight | utility or compressor on with the plant shut | metered draw x minutes to the next morning |
| Air leaks | compressor power in breaks, when nobody uses air | breaks and nights: drop in that power x hours; production hours: power expected at the same output before the repair minus metered power, held between 1.0x and 1.5x the break figure |
| Evening peak | a flexible load running 18:00 to 22:00 | kWh moved x the peak surcharge (rupees only) |
| Drawing more | hourly power against the motor's own model of power vs output | drop in loaded power after the repair x hours run |

**Health, from one 45-byte packet per capture**

| Rule | Source |
| --- | --- |
| Vibration zone C or D, with a 1x / 2x diagnosis (unbalance or misalignment) | ISO 20816-3; ISO 10816-1 Class I below 15 kW |
| Bearing wear: envelope-spectrum peak at BPFO, BPFI or BSF above 3.2x the background | Bearing geometry; simulation A puts the 1% false-alarm point at 2.7 |
| Temperature above 85 °C, or 15 °C above the motor's own normal | |
| Anomaly score 0 to 100 against the motor's own two-week baseline | Robust z-score on six features |

Every alert needs **three hits in a row**. During the 14-day baseline the gateway measures and
changes nothing: energy alerts start on day 15; health alerts fire from day 1.

**A saving is credited only with two keys:** a named person taps Done, and the meter sees the
result within 15 minutes. A motor that stops with nobody confirming it is logged, not credited. A
meter that goes silent confirms nothing: the gateway holds the motor's last known state, so a
dropped panel node can never be read as a switch-off. After a repair the motor's "own normal" is
learned again, so getting better is not flagged as an anomaly.

## For the auditor or lender

Open **Savings**, then *Open the verification report*. It is one printable page: the claim, the
baseline, every cause with how it is measured, every alert including the ones that saved nothing,
who confirmed what, and the hash of the last ledger row.

To check it without trusting the gateway, download the ledger and run

```bash
python tools/verify_ledger.py kaan_mv_ledger.csv <head hash from the report>
```

The script uses only standard Python and none of KAAN's code. It re-computes every hash and
reports the first row that was edited, removed, inserted or re-ordered. Giving it the head hash
also proves no rows were dropped from the end.

## Results from this code

All synthetic. Compare them with the deck before quoting either.

| | Deck | This prototype |
| --- | --- | --- |
| **A.** IIS3DWB catches | 64% at 0.03 g, 100% from 0.05 g | 88% at 0.03 g, 100% from 0.05 g |
| **A.** MPU6050 catches | 61% at 0.8 g, 100% at 1.2 g, about 24x stronger knocks | 57% at 0.8 g, 98% at 1.2 g, 100% at 1.6 g, about 32x |
| **A.** Velocity RMS change at a 2 g fault | under 2% | +3.3% |
| **B.** Plant twin baseline | 732 MWh/yr, compressors 24.9%, non-productive 7.1% | 736 MWh/yr, 24.4%, 6.8% |
| **B.** Energy per unit fell (median) | 2.9% / 5.2% | 3.2% / 6.1% |
| **B.** Before/after on the bill, how far off (90th pct) | 207% / 105% | 209% / 109% |
| **B.** Per-event ledger, how far off (90th pct) | 3.6% / 4.3% | **7.0% / 6.4%**, typically 3% low |
| Impact model (slide 10) | 16.2 to 39.6 MWh, ₹1.39 to 4.30 lakh net, 1.7 to 8.6 months | identical |
| Health-node battery | 1.5 to 6 years | 2.8 to 10 years on datasheet currents |

Two things to act on:

- **The ledger claim.** This implementation does not reproduce "within about 4% in 9 of 10
  factories". It is within 7% in 9 of 10, within 10% in 38 and 40 of the 40 factories, and its
  typical error is 3%, leaning low. With nobody acting it credits exactly 0 kWh. Quote 7%, not 4%.
  The comparison with the bill (209% / 109% off) holds either way.
- **How the leak credit got there.** Crediting leak repairs only from compressor power in breaks
  read 16% low, because it cannot see a trim compressor running less. Crediting production hours
  from a before-repair model of system power against output removed the bias but added noise. The
  ledger now uses the break figure as a floor and lets the model lift it by at most 1.5x. The cost:
  it over-credited in 9 and 6 of the 40 factories, by at most 5.4%, where the earlier version never
  exceeded 1.5%.
- **A crediting bug the simulation caught.** The first version credited a motor switched off on a
  Saturday night all the way to Monday morning and over-credited by 15 to 45%. Overnight credits
  now stop at the next morning. Keep that rule if the ledger is rewritten.

The plant twin's motor loadings and air demand were tuned so its baseline matches the deck's
stated plant (732 MWh/yr, 24.9%, 7.1%). Its outputs were not tuned.

## Interfaces

**Node ingest (HTTP, JSON)**

| Endpoint | Body | Sent by |
| --- | --- | --- |
| `POST /ingest/energy` | `{"node": "PN-A", "readings": [{"ch": 0, "w": 4120, "var": 2510, "pf": 0.85, "v": 236.1, "a": 20.5}]}` | panel energy node, every 10 s |
| `POST /ingest/health` | `{"packet": "<45 bytes as hex or base64>", "rssi": -92, "snr": 7.5}` | LoRa receiver via `tools/lora_bridge.py` |
| `POST /ingest/production` | `{"t": 480, "units": 118}` | ERP export or a counter, hourly |
| `POST /api/ack` | `{"id": 12, "by": "Ravi"}` | the phone, when someone taps Done |

The panel node sends what one ATM90E32 phase measures (watts, vars, PF, volts, amps on input `ch`, 0 to 5) and
knows nothing about motors. The gateway maps (node, input) to a motor from `panel` and `channel` in the site file,
so a crossed cable is fixed on the installer page, not by reflashing. Motor kW is |w| x 3 / 1000 (one CT per
motor, balanced load). The old `{"asset_id", "kw", "pf"}` form is still accepted.

Readings may carry `t` (minutes since the site epoch), `ts` (Unix seconds) or nothing (stamped on
receipt; `age_s` backdates buffered readings). A reading for a minute the gateway already closed is booked into
that day's energy if the motor's meter was silent that minute (the node's offline buffer), and never raises an alert.

**Other pages and calls:** `GET /setup`, `/commission`, `/labels` (`?base=http://...` sets the address in the QR
codes), `/floor` (`?lang=ta`, `?gate=off`), `/m/<motor>` (the QR target), `/api/commission`, `/api/floor`,
`/api/summary`; `POST /api/commission/swap`, `/api/commission/ct`, `/api/commission/signoff`. With
`run_gateway.py --site`, swaps, CT changes and the sign-off are saved back to the site file.

**Modbus TCP, read-only, port 5020** (function codes 3 and 4; every write is refused)

| Register | Value |
| --- | --- |
| 0 | magic 0x4B41 |
| 2 to 5 | number of motors, site day, minute of day, mode (0 production, 1 break, 2 shut) |
| 6-7, 8-9 | site kW x100, kWh today x10 |
| 10 | energy-per-unit index x10, verified (1000 = baseline) |
| 11-12, 13-14 | verified kWh saved x10, verified kg CO2 |
| 15 | open alerts |
| 100 + 20n | motor n: state, kW x100, PF x1000, kWh x10 (2), non-productive kWh x10 (2), saved kWh x10 (2), health index, anomaly score, velocity mm/s x100, ISO zone 1 to 4, bearing °C x10, envelope ratio x100, open alerts, rated kW x10 |

**OPC UA, optional, port 4840:** the same values with names under `Objects/KAAN`. Checked with an
OPC UA client during development, but not part of the automated tests; writes are refused. Not tested against Power Monitoring Expert or a Panel Server.

**The health packet** is 45 bytes, inside India's 51-byte IN865 cap at the slowest data rates. The
layout is in `kaan/packet.py` and `firmware/common/kaan_packet.c`.

## Firmware and bench bring-up

`firmware/common` is plain C99. It streams a 2-second capture through two decimating paths, so
the capture never sits in RAM (96 kB of state). On a PC it matches the Python reference within
1% on acceleration RMS and kurtosis, 2% on velocity and 5% on band energy, and makes the same
alarm decision on all seven test captures.

The sketches are a starting point, written from datasheets and library documentation. They parse
without warnings under `g++ -Wall -Wextra` against the stand-in headers in
`firmware/host_test/stubs`. Those headers were written by hand to match what the sketches call, so
this catches mistakes in our code and nothing more: the first PlatformIO build may still show a
signature that differs in the real library.

| Sketch | Board assumed | First things to check on the bench |
| --- | --- | --- |
| `health_node` | Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262) + IIS3DWB breakout | WHO_AM_I reads 0x7B; no FIFO overruns over 2 s; pin numbers; sleep current |
| `panel_node` | ESP32 + 2x ATM90E32 (CircuitSetup 6-channel layout) | voltage and CT gains against a reference meter; CT direction; Wi-Fi to the gateway |
| `lora_receiver` | Heltec WiFi LoRa 32 V3 on the gateway's USB port | packets arrive; RSSI across the shop floor |

The prototype gates from the deck, and where each will be measured:

1. **Seeded faults detected.** Bench rig, then `python run_gateway.py` with the real health node.
2. **Metered kW within ±2% of a reference meter.** Calibrate `VOLTAGE_GAIN` and `CT_GAIN` in
   `panel_node/src/main.cpp` per channel. One CT per motor assumes a balanced load.
3. **Battery life of a year or more, from measured current.** Put the measured currents into
   `PARTS` in `sims/battery_model.py` and re-run. On the Heltec board expect about 3 years at hourly
   captures, not 10: see `docs/HARDWARE_REVIEW.md`, which also covers mounting, CT safety, the voltage
   reference, antennas through a steel panel and the gateway's clock, UPS and storage.

The panel node goes inside a starter panel. It must be fitted de-energised by a licensed
electrician (CEA Safety Regulations 2023). It only measures.

## Known limits

- `run_gateway.py` saves its state every minute and resumes after a restart or a power cut, with
  the baseline and ledger intact. Up to a minute of readings before a hard power cut is lost. The
  demo (`run_demo.py`) always starts from Day 1.
- Changing the site file means a new baseline (`--fresh`): motors cannot be added mid-run yet.
- One site, one production line, one shift calendar. Holidays are not modelled.
- The Hindi and Tamil text was written for the prototype and needs a native-speaking technician
  to read it before the pilot.
- The health node sends plain LoRa point to point, not LoRaWAN, and packets are not encrypted.
- The web app has no login. Workspaces only choose the home page and shortcuts; they do not limit what a
  person can see or do. It asks for a name before the first Done and records it in the ledger, but does not
  check who is typing. It is meant for the gateway's own Wi-Fi.
- The web app can be added to a phone's home screen. A full offline install needs HTTPS, which
  the gateway does not serve yet.
- No cloud, no multi-site view and no native app. The deck places cluster benchmarks at 10 sites
  or more; none of that is needed to pass the prototype or pilot gates.
- Text messages are one segment each (160 characters in English, 70 in Hindi or Tamil) and are cut to fit.
  Each person gets at most 4 an hour and 12 a day, and the same alert on the same motor at most once in 12 hours.
  Alerts of the same kind at the same moment go out as one message. Only a simulated modem has been tested.
- The installer page and the certificate are in English only. The floor screen's spoken alerts depend on the
  voices installed on the screen's computer; Tamil voices are often missing.
- The gateway warns when its clock was never set or jumped, but has no clock battery of its own yet (see
  `docs/HARDWARE_REVIEW.md`).
- Upgrade leads use a flat 30% saving for a drive on a throttled load. That is an assumption to
  confirm with a flow survey, and it is not counted in any saving.

## Assumptions in one place

| | Value | Where |
| --- | --- | --- |
| Electricity, all-in | ₹8.00 per kWh | `kaan/site.py` |
| Evening peak, 18:00 to 22:00 | + ₹1.875 per kWh (TN HT, 25% on ₹7.50) | `kaan/site.py` |
| Grid emission factor | 0.710 tCO2 per MWh (CEA v21) | `kaan/site.py` |
| Shifts | 06:00 to 22:00, six days, six breaks a day | `kaan/site.py` |
| Habits | left on in 70% of breaks; overruns on 35% of days; utilities on overnight 20% of nights; leaks 30% of air demand | `kaan/twin/plant.py` |
| Baseline | 14 days, nothing changed | `kaan/site.py` |
| Alert | three hits in a row | `kaan/gateway/engine.py` |

## Submission pack

`submission/` holds what the Yuva Yodha Phase 2 form asks for: the architecture diagram (PNG and PDF), the
15-slide deck (PDF), the screenshot zip, paste-ready form answers and the demo video script. The diagram and
deck are built from the HTML in `submission/src/`.

The screenshots come from the first dashboard at `/classic`, whose links open a given view directly:
`/classic?tab=alerts&lang=ta&open=fix`, `/classic?tab=motors&asset=W1`, `&strip=min` to shrink the simulator
strip, and `/phone.html?src=/classic%3Ftab%3Dalerts` to show it at phone width on a laptop. The web app takes
the same `?tab=` and `?asset=` links and opens the matching page, and its own pages have addresses such as
`/#/motors/W1` and `/#/alerts`.
