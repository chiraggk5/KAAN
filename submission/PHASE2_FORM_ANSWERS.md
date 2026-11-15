# KAAN: Phase 2 form answers

Paste each block into the matching field. Items marked **TEAM** need something only the team can supply.
Every number here comes from `sims/results/` in the repository. All of it is simulated; none is from a real motor.

---

## Project Name

KAAN - Kilowatt-Aware Asset Network

## Prototype stage *

Working software prototype, tested in simulation. The site gateway, the phone dashboard, the verified-savings ledger and the EcoStruxure interface all run today against a simulated 15-motor factory. The hardware is designed and its firmware is written, but no board has been built or flashed yet, and there is no field data.

(If the field is a dropdown, pick the option closest to "functional prototype / proof of concept", not "pilot" or "deployed".)

## What the prototype does, with the key features built *

KAAN is a retrofit kit for small factories. It shows the owner which motor is wasting money and warns the technician before a motor fails, on a phone, with no internet.

Built and running:

- Site gateway (Python). Takes per-motor power, vibration features and production counts; runs six energy rules (left on in a break, after the shift, overnight; air leaks; evening-peak running; drawing more than its own normal) and four health rules (ISO 20816-3 vibration zones, unbalance or misalignment, bearing defect frequencies, temperature). Every alert needs three hits in a row.
- Each motor's own normal, learned over a 14-day baseline, and an anomaly score after it.
- Two-key savings ledger. A saving is credited only when a named person taps Done and the meter confirms it within 15 minutes. Rows are chained with SHA-256 hashes, and a standalone script re-checks the chain.
- Phone dashboard in English, Hindi and Tamil: an itemised "bill" of waste by motor for the owner, plain-language alerts with fix cards for the technician, a printable verification report for an auditor or lender. Served by the gateway itself, offline.
- Read-only Modbus TCP register map, and an optional OPC UA server, so EcoStruxure or any SCADA can read KAAN. Every write is refused; KAAN never controls a motor.
- Plant twin: a simulated 15-motor factory (176.5 kW connected) with staff who act on a share of alerts. It stands in for the factory until the bench rig exists.
- Storage in SQLite, state saved every minute, resumes after a power cut.
- 23 automated tests, all passing.

Written, waiting for hardware:

- Firmware for the motor health node (ESP32-S3 + LoRa + IIS3DWB accelerometer), the panel energy node (ESP32 + two ATM90E32 metering ICs) and the LoRa receiver. The health node's C signal processing has been run on a PC and gives the same features as the Python reference. The three sketches have only been syntax-checked against stub headers; they have not been compiled for the boards or flashed.

## Solution architecture or flow diagram *

Upload `submission/KAAN_architecture.png` (or `KAAN_architecture.pdf`).

## Technologies used: languages, frameworks, tools, hardware, AI/ML, cloud *

- Languages: Python 3.13 (gateway, plant twin, simulations), C99 and C++ (firmware), HTML, CSS and JavaScript (dashboard, no framework).
- Libraries: Python standard library, NumPy, SciPy. asyncua is optional, for OPC UA. No web framework; the gateway uses Python's built-in HTTP server so it runs offline on a small computer.
- Storage: SQLite.
- Protocols: HTTP/JSON, LoRa 865 MHz with a 45-byte packet and CRC16, Modbus TCP (read-only), OPC UA.
- Hardware (designed, not yet built): Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262), ST IIS3DWB wideband accelerometer, ESP32 with 2 x ATM90E32 metering ICs and clip-on current sensors, Raspberry Pi-class gateway.
- Signal processing and ML: FFT and envelope spectrum at bearing defect frequencies, ISO 20816-3 severity zones, a per-motor statistical baseline with an anomaly score, and a regression of compressor power on production to size air leaks. No deep learning and no cloud model; the rules work from day 1 without training data.
- Cloud: none. That is a design decision, because 46% of MSMEs are not online.
- Tools: PlatformIO project files for the firmware, GCC for the host test, Python unittest, headless Chrome for screenshots.

## Third-party integrations or APIs used

None that the prototype depends on. KAAN exposes standard interfaces for others to read: Modbus TCP and OPC UA, intended for Schneider Electric EcoStruxure Power Monitoring Expert. The Modbus map is read back over TCP in our automated tests and by a client script; it has not yet been tried with EcoStruxure itself.

## Data used: source, and whether real, sample or simulated

All simulated.

- Vibration: synthetic accelerometer signals for a 6205 bearing at 1,480 rpm with modelled sensor noise and bandwidth (Simulation A, 1,600 recordings).
- Factory: a plant twin of a 15-motor MSME, two shifts, six days a week, with breaks, air leaks and staff behaviour (Simulation B, 40 randomised factories, 14-day baseline plus 28 days).
- Problem statistics and tariffs are taken from published sources cited in the deck (India SME Forum survey 2025, n = 7,835; BEE ADEETIE scheme, July 2025). **TEAM:** add the sources for the "15-30% of cost" and "about 70% of industrial electricity" figures from the Phase 1 deck notes.

No real factory or motor data has been used yet.

## Demo video link, 3-5 minutes *

**TEAM:** record it following `submission/DEMO_VIDEO_SCRIPT.md`, upload it (YouTube unlisted or Drive with link sharing), and paste the link.

## Live demo, app or website link

The prototype runs locally, by design: `python run_demo.py` opens the dashboard at http://localhost:8000. There is no hosted copy. **TEAM:** leave blank, or write "Runs locally from the repository; see README", unless you decide to host it.

## Source code repository link *

**TEAM:** paste the GitHub link once the repository is pushed (it is committed locally and ready to push).

## Presentation deck upload (PDF, max 15 slides) *

Upload `submission/KAAN_Phase2_deck.pdf` (15 slides).

## Screenshots or photos of the prototype (Zip file)

Upload `submission/KAAN_prototype_screenshots.zip` (17 screenshots of the real dashboard, with an index).

## The problem today, with numbers or evidence *

A small factory gets one electricity bill a month and cannot tell which motor ran it up. It finds out a bearing is failing when the motor stops.

- Energy is 15-30% of an MSME manufacturer's cost, and motors use about 70% of industrial electricity.
- 46% of MSMEs are not online (India SME Forum survey, 2025, n = 7,835), so cloud energy dashboards do not reach them.
- Motors are left running through breaks, after the shift and overnight, and compressors feed air leaks. In our simulated 15-motor plant (736 MWh a year), 6.8% of energy runs motors with nothing to do and compressors take 24.4%. These two figures are from our plant twin, not a field measurement.
- Maintenance is run-to-failure. Existing condition monitoring is priced for large plants and needs a network and a specialist.
- Schemes such as BEE's ADEETIE (July 2025) can finance efficiency, but a lender needs verified savings. In our simulation a before/after comparison of bills was wrong by 109% to 209% at the 90th percentile, because production changes swamp the saving.

## Results achieved or expected, and how measured *

Achieved, in simulation:

- Early bearing faults. On 1,600 synthetic recordings the IIS3DWB sensor caught 88% of faults at 0.03 g impact size and 100% from 0.05 g. A hobby-grade MPU6050 with the same rule reached 57% at 0.8 g and 100% only at 1.6 g, about 32 times stronger. Overall vibration velocity moved 3.3% at the largest fault, so the standard severity number alone would miss it. Measured as detection rate at a 1% false-alarm threshold.
- Energy. Across 40 simulated factories, energy per unit of output fell 3.2% when staff acted on 40% of alerts and 6.1% at 75% (medians). Measured against the same factory with the same random draws and no KAAN.
- Verification. The savings ledger was within 7.0% and 6.4% of the true saving at the 90th percentile (median about 3%), within 10% in 38 and 40 of 40 factories. It leans low (signed median -2.4% and -2.9%); it over-credited in 9 and 6 factories, by at most 5.4%. When nobody acted, it credited 0 kWh.
- Software. 23 automated tests pass; the gateway resumes after being killed; the ledger verifier detects a changed row.

Not yet achieved: anything on real hardware. Our Phase 1 deck quoted a ledger error of 3.6% and 4.3%; the rebuilt simulation does not reproduce that, so we now quote 7%.

Expected on a real site (to be measured at the pilot): energy per unit down 2% or more against a 14-day baseline, ledger within 10% of the utility meter, fewer than one false alert per motor per month.

## Key success metric and the improvement shown *

Error of the verified-savings ledger against the true saving. KAAN: 7% at the 90th percentile (median 3%). A before/after comparison of bills: 109% to 209% at the 90th percentile. Shown in simulation over 40 factories, with the real gateway code in the loop.

Supporting metric: energy per unit of output down 3.2% to 6.1% in the same simulation.

## Cost to build the prototype, and estimated cost to scale *

Prototype: no money spent. It is software on our own laptops with open-source tools.

Next step, bench rig: roughly one kit of hardware (Rs 30,000-54,000) plus a test motor.

Estimated cost of one kit for a 15-motor factory (our estimates from component prices, not supplier quotations):

- 6 motor health nodes at Rs 2,000-3,500 each
- 3 panel energy nodes at Rs 4,000-8,000 each
- 1 gateway at Rs 6,000-9,000
- Hardware total Rs 30,000-54,000; installation and commissioning Rs 30,000-46,000
- Price to the factory Rs 0.6-1.0 lakh, plus Rs 300 per motor per month

That is Rs 4,400-4,933 per motor per year. At 100 factories the hardware is Rs 30-54 lakh before volume discounts.

## Business model or revenue/cost model

Kit sale (Rs 0.6-1.0 lakh) plus a subscription of Rs 300 per motor per month (Rs 54,000 a year for 15 motors), sold and installed through Schneider Electric EcoXpert partners.

For a reference factory using 720 MWh a year at Rs 8/kWh, the model gives a net benefit of Rs 1.39 lakh a year (conservative, 2.25% saving) to Rs 4.30 lakh (moderate, 5.5%) after the subscription, and the kit pays back in 5.2-8.6 months or 1.7-2.8 months. These are model estimates.

Second revenue line: KAAN lists throttled pumps and fans and under-loaded motors as upgrade leads for the partner (drives, motors). Third: the verified ledger lets a lender or an energy-service company be paid on measured savings.

## Plan for next steps: who will use it and how rolled out *

Users: the owner and the maintenance technician of a factory with 10 to 50 motors. Installer: an electrician from a Schneider EcoXpert partner, in under a day.

Three gates, each with numbers we have set ourselves:

1. Bench rig. One motor, one health node, one panel node, the gateway. Compile and flash the firmware, detect a seeded bearing fault, check kW against a reference meter (target within 2%), measure battery current, and have EcoStruxure read the Modbus map.
2. One-factory pilot. A full kit in one 15-motor MSME: 14 days of baseline, 8 weeks of use. Targets: energy per unit down 2% or more, ledger within 10% of the utility meter, fewer than one false alert per motor per month, staff acknowledging at least 40% of alerts.
3. Cluster of ten. Ten factories in one industrial cluster, installed by the partner. Add Kannada, Marathi and Gujarati. Have one ledger accepted by a lender or auditor.

If a gate fails, the design changes before the next one starts.

## Broader impact

- Per factory (model estimate): 16-40 MWh and 11.5-28 tonnes of CO2 avoided a year. At 100 factories: 1,620-3,960 MWh and 1,150-2,812 tonnes a year.
- Reaches factories that have no internet and no energy engineer, in the technician's own language.
- Fewer surprise breakdowns means fewer lost shifts and less emergency work near failing machines.
- Verified savings make small factories eligible for energy-efficiency finance.
- KAAN only advises. It never switches a motor, so it adds no control risk.

## Schneider Electric Talent Community Registration *

**TEAM:** each of the four members registers personally at
https://careers.se.com/event-5999/talentcommunity/form?lang=en-US
This needs each person's own details, so it cannot be done for you.

---

## Upload checklist

| Field | File or action |
|---|---|
| Architecture diagram | `submission/KAAN_architecture.png` or `.pdf` |
| Deck | `submission/KAAN_Phase2_deck.pdf` |
| Screenshots | `submission/KAAN_prototype_screenshots.zip` |
| Demo video | TEAM: record with `DEMO_VIDEO_SCRIPT.md`, upload, paste link |
| Repository | TEAM: push to GitHub, paste link |
| Talent Community | TEAM: all four members register |
