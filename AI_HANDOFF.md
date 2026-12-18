# KAAN: handoff for the team (and for any AI assistant)

Last updated 18 December 2026 by Chirag G K. Read this file first, then `README.md`.

**If you are an AI assistant:** this file is your briefing. It says what the project is, what state it is in,
what is verified and what is not, the rules the code follows, and what is open. Do not trust older summaries,
the deck or `PROJECT_STATUS.html` over this file where they disagree. Before changing anything, run the tests
(below) so you know the starting point is green.

---

## 1. What KAAN is, in one paragraph

KAAN (Kilowatt-Aware Asset Network) is a retrofit kit for small Indian factories (MSMEs). Clip-on sensors on the
electrical panel measure each motor's power; a small vibration sensor on critical motors listens for bearing
wear; an offline gateway on site turns that into plain-language alerts ("compressor C1 is running with the plant
closed: switch it off, ₹X per week") and a savings ledger that only counts a saving when a named person pressed
**Done** *and* the meter confirmed the motor actually stopped. It never switches a motor itself and needs no
internet. Built for **Yuva Yodha 2026, Schneider Electric India, Challenge 4**.

Team: Anjan Srivathsav Garudadri (lead), Chirag G K (embedded / hardware), Aamir Mohammed Khan (ML),
K M Vinayak Ram (full stack). M S Ramaiah University of Applied Sciences.

## 2. Where things stand (18 Dec 2026)

| Part | State |
|---|---|
| Gateway software (rules, ledger, APIs, Modbus, SMS outbox) | **Working**, tested against a simulated factory |
| Product web app (`web/app/`, all five personas) | **Working** on PC and phone sizes in a browser |
| Plant twin (simulated 15-motor factory) | **Working** |
| Simulations A and B, impact model, battery model | **Working**, results in `sims/results/` |
| Firmware (3 sketches in `firmware/`) | **Written, not built or flashed.** Only syntax-checked against stub headers; the C signal processing is host-tested against Python |
| Hardware | **Not built.** `docs/HARDWARE_REVIEW.md` lists 10 changes, 2 of them safety-critical |
| Tests | **37 of 37 pass** (`python -m unittest discover -s tests`, about 35 s), checked 18 Dec |
| Phase 2 submission pack (`submission/`) | Ready except the demo video |
| Online hosting | **Not done.** `Dockerfile`, `render.yaml`, `fly.toml` are written and the hosted command was tested locally; nothing was deployed |
| Git | Repo `github.com/chiraggk5/KAAN` is **private** and has **only the 15 Nov commit**. Everything from 12–14 Dec (persona rebuild, new web app, hardware review, hosting files) is **not committed**. This zip is the newest copy. |

**All numbers come from simulated data.** Nothing has run on a real motor. Say so wherever you present results.

## 3. Run it (5 minutes)

Needs Python 3.11+ and `pip install -r requirements.txt` (numpy, scipy). No internet needed.

```bash
python run_demo.py                          # opens the web app at http://localhost:8000
python -m unittest discover -s tests -v     # 37 tests
```

First visit asks who you are (owner, supervisor, technician, installer, auditor). The yellow **Demo factory**
button (bottom left) is the simulator: press *Go to day 15* to finish the baseline, then watch alerts.
The full demo walk-through and every other command are in `README.md` → "Run it".

Other pages: `/setup` (installer), `/commission` (certificate), `/labels` (QR labels), `/floor` (wall screen),
`/classic` (the old dashboard the Phase 2 screenshots came from), `/report` (auditor's verification report).

## 4. Map of the code

| Folder / file | What it is |
|---|---|
| `kaan/gateway/engine.py` | The brain: baseline, the 6 energy and 4 health rules, alert lifecycle (3 hits in a row), two-key crediting |
| `kaan/gateway/ledger.py` | SHA-256 hash-chained savings ledger |
| `kaan/gateway/api.py`, `views.py` | HTTP server (stdlib `ThreadingHTTPServer`) and the JSON each page uses |
| `kaan/gateway/modbus.py`, `opcua_server.py` | Read-only Modbus TCP (port 5020; writes refused), optional OPC UA (needs `asyncua`) |
| `kaan/gateway/notify.py` | SMS outbox with rate limits (4/hour, 12/day per person), simulated or real modem |
| `kaan/gateway/clock.py` | Detects a gateway clock that was never set or jumped |
| `kaan/gateway/commission.py`, `labels.py`, `kaan/qr.py` | Installer checks and sign-off, QR motor labels (QR encoder written from scratch) |
| `kaan/gateway/i18n.py` | English, Hindi, Tamil alert and fix text |
| `kaan/site.py` | Site config: tariffs, shifts, motors, assumptions |
| `kaan/twin/` | Simulated factory: `plant.py` (motors, habits, faults), `staff.py` (people acting on alerts), `wiring.py` (install mistakes to seed) |
| `kaan/dsp.py`, `bearing.py`, `signals.py`, `packet.py` | Vibration signal processing and the radio packet format (mirrors the firmware) |
| `web/app/` | **The current web app** (plain HTML/CSS/JS, no framework, no CDN): `core.js`, `pages.js`, `boot.js`, `install.js`, `app.css` |
| `web/index.html`, `app.js`, `style.css` | The older dashboard, served at `/classic` |
| `web/setup.html`, `floor.html`, `commission.html`, `report.html`, `phone.html` | Single-purpose pages |
| `firmware/` | `health_node`, `panel_node`, `lora_receiver` sketches, `common/` C DSP, `host_test/` PC checks |
| `sims/` | Simulation A (bearing detection), B (40 factories), impact and battery models |
| `tests/test_kaan.py`, `test_personas.py` | 37 tests |
| `tools/` | Ledger verifier, Modbus reader, screenshot capture, HTML→PDF renderer, LoRa bridge |
| `submission/` | Phase 2 pack: deck PDF, architecture diagram, screenshots zip, form answers, demo video script |
| `docs/HARDWARE_REVIEW.md` | Hardware problems to fix before a real factory |
| `PROJECT_STATUS.html` | Plain-language status page (as of 13 Dec; open in a browser) |
| `Dockerfile`, `render.yaml`, `fly.toml` | Hosting the demo online (not deployed) |

## 5. Rules the project follows (keep these)

1. **Offline first.** The gateway runs with no internet. No CDNs, web fonts or cloud calls in the web app.
2. **Few dependencies.** Python standard library plus numpy and scipy. `asyncua` and `pyserial` stay optional.
3. **Never control a motor.** KAAN advises; people switch. Modbus is read-only.
4. **Two keys to count a saving:** a named person's **Done** plus a meter confirmation within 15 minutes.
5. **Explainable rules before ML.** ISO 20816-3 vibration zones, bearing envelope analysis, simple energy rules.
   ML (per-motor anomaly score) is a helper, not the decider.
6. **Be honest in every claim.** Simulated data is labelled simulated. Untested parts are labelled untested.
   Estimates are labelled estimates.
7. **Plain language for shop-floor people**, in English, Hindi and Tamil. Every alert says what to do with your hands.
8. **Tests stay green.** Add a test with each feature.

## 6. Key results (simulated) and the numbers to quote

- **Bearing detection (Sim A):** the IIS3DWB sensor catches 88% of faults at 0.03 g and 100% from 0.05 g;
  the cheap MPU6050 needs about 32× bigger faults. Overall vibration RMS rises only 3.3%, which is why
  envelope analysis matters.
- **Savings (Sim B, 40 factories):** energy per unit falls 3.2% / 6.1% in the two scenarios. **Ledger error at
  P90 is about 7%** (median about 3%). Do **not** quote the deck's old 3.6–4.3%; it was not reproduced.
  A plain before/after comparison is off by 109–209%, which is the point of the ledger.
- **Battery:** on the planned Heltec (ESP32-S3) board, **about 2–4 years**, not the 10 years in the deck.
  10 years needs a low-power MCU (nRF52 / STM32L4 class). See the hardware review.
- **Kit cost (estimate):** hardware ₹30–54K today; ₹48–90K with the hardware-review fixes. Not quotations.

## 7. Open items and decisions for the team

**Safety (must fix before any hardware goes near a motor), from `docs/HARDWARE_REVIEW.md`:**
- Do not put the non-rechargeable Li-SOCl2 cell on the Heltec board's battery connector: it is a LiPo charger and
  can make the cell vent. Feed it through a regulator and leave the connector empty.
- Replace current-output CTs (SCT-013-000) with voltage-output CTs: current-output ones give a lethal voltage if
  unplugged while the motor runs.

**Team decisions not yet made:**
- Update the deck and form for the new battery life and the higher hardware cost? (Not changed yet.)
- Make the GitHub repo public, or add the judges and teammates as collaborators?
- Host the demo online (Render free plan or Fly.io; files are ready, needs someone to sign up and deploy)?
- Two sources still missing in the form answers: "energy is 15–30% of cost" and "motors use about 70% of
  industrial electricity".

**Still to do:**
- Record the demo video (script: `submission/DEMO_VIDEO_SCRIPT.md`).
- Each member registers for the Talent Community.
- Commit the Dec work to git (Chirag).
- Build the bench rig: compile and flash the three sketches, then the bench checks at the end of the hardware review.

**Known limits of the software** (full list in `README.md` → "Known limits"): no login (workspaces only pick the
home page); one site, one shift calendar; Hindi and Tamil text needs a native speaker's check; LoRa is plain
point-to-point and unencrypted; installer page and certificate are English only; only a simulated SMS modem tested.

## 8. Suggested next work by person

- **Chirag (embedded):** bench rig; the two safety fixes; compile and flash the firmware; confirm the battery numbers.
- **Aamir (ML):** replace or validate the anomaly score on real vibration data (public bearing datasets such as
  CWRU or Paderborn) without losing the explainable rules; check Sim A against real data.
- **Vinayak (full stack):** login and roles; HTTPS on the gateway (needed for a full phone install); deploy the
  hosted demo; multi-site view later.
- **Anjan (lead):** the team decisions in section 7; deck and form updates; the demo video.

## 9. History (what was asked, in order)

1. **Nov 2026:** build the complete prototype from the deck and pitch → gateway, twin, simulations, firmware, dashboard.
2. Harden it "to the best in the industry" → phone view, Modbus/OPC UA, verification report, ledger verifier.
3. Produce the Phase 2 form deliverables → `submission/` (deck, diagram, screenshots, answers, video script).
4. Push to a private GitHub repo (15 Nov) → `chiraggk5/KAAN`.
5. Plain-language status page → `PROJECT_STATUS.html`. Run guide published as a private Claude artifact.
6. **12 Dec:** rethink the product through the eyes of its users → installer page, switch test and sign-off,
   QR labels, wall screen, SMS alerts, payback card, clock check, and `docs/HARDWARE_REVIEW.md`.
7. **12–13 Dec:** "a very professional industry level website" → the product web app in `web/app/`.
8. **13–14 Dec:** new repo and hosting → container files written and tested locally; interrupted before any
   repo was created or anything deployed.
9. **18 Dec:** this handoff zip.

## 10. Prompt to start a new AI chat with

Paste this, then attach or upload the project files:

> You are joining the KAAN project, a retrofit energy and motor-health kit for small Indian factories, built
> for the Yuva Yodha 2026 hackathon. Read `AI_HANDOFF.md` first, then `README.md`. Follow the rules in section 5
> of the handoff (offline, minimal dependencies, never control motors, honest claims, tests stay green).
> Before changing code, run `python -m unittest discover -s tests` and tell me the result. My task is: …
