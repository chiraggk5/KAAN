# KAAN hardware review: what has to change before a real factory

Written December 2026 after walking the product through the eyes of the people who will install, fix, run, pay
for and audit it. The software side of that review is in the code (installer page, labels, floor screen, text
messages, payback card). This note is the hardware side: the parts of the current design that would fail, or
fail quietly, on a real shop floor.

None of this is tested on hardware yet. The firmware has not been compiled or flashed. Prices are our own
estimates from retail component prices in India, not supplier quotations.

## Summary

| # | Finding | Who it hurts | Severity |
|---|---|---|---|
| 1 | Heltec V3 battery connector is a LiPo charger: a primary lithium cell there can be charged and vent | Technician, owner | **Safety, must fix** |
| 2 | Battery life is 1.9 to 3.6 years on the ESP32-S3 board, not the 10 years in the deck | Owner, technician | High |
| 3 | Strap or magnet mounting loses the 2 to 6 kHz bearing band | Technician | High |
| 4 | Current-output CTs (SCT-013-000) give lethal voltage if unplugged under load | Installer | **Safety, must fix** |
| 5 | Panel node has one single-phase voltage reference | Installer | Medium |
| 6 | LoRa and Wi-Fi from inside a steel MCC barely get out | Installer, supervisor | Medium |
| 7 | Bearing temperature is the accelerometer's die temperature | Technician | Medium |
| 8 | Gateway has no clock battery, no UPS, and writes to an SD card | Owner, auditor | Medium |
| 9 | SIM800-class 2G modems are losing network in India | Supervisor, owner | Medium |
| 10 | CT position on VFD and star-delta motors is not specified | Installer | Medium |

Adding everything below costs about **Rs 18,000 to 36,000 per 15-motor kit**, taking hardware from Rs 30,000-54,000
to about **Rs 48,000-90,000**. See "What it does to the price" at the end. The deck and the form are not changed:
that is a team decision.

## 1. Motor health node

### 1.1 Do not put a primary cell on the Heltec battery connector (safety)

The Heltec WiFi LoRa 32 V3 has an on-board charger on its JST battery connector, meant for a rechargeable LiPo.
The battery model assumes a 3.6 V lithium thionyl chloride (Li-SOCl2) primary cell. If that cell goes on the JST
connector and the board is ever powered from USB (a technician reflashing it on the bench, say), the charger will
try to charge a non-rechargeable cell. Li-SOCl2 cells can vent or burst when charged.

Fix: feed the cell into the 3V3 rail through a low-quiescent LDO or directly (3.6 V nominal is inside the ESP32-S3's
3.0 to 3.6 V range only when fresh; a buck-boost such as TPS63031 is safer), with a reverse-protection diode, and
leave the JST connector empty. Label the enclosure "primary cell, do not charge". For the production node, design a
board without a charger at all.

Never use a LiPo on a motor. Motor skins run at 60 to 80 C in summer near a furnace, and LiPo cells are rated to
about 60 C.

### 1.2 Battery life on this board is 2 to 4 years, not 10

`sims/battery_model.py` gives 10 years because it assumes a low-power MCU (nRF52 or STM32L4 class: about 6 mA active,
a few uA asleep). The prototype board is an ESP32-S3 with USB-serial, an LDO and an OLED on board. With its
sleep and active currents in the same model:

| Capture interval | LoRa spreading factor | Low-power MCU (model) | Heltec V3 (ESP32-S3) |
|---|---|---|---|
| 60 min | SF7 | 10.0 years (shelf-life cap) | 3.6 years |
| 60 min | SF10 | 10.0 years | 3.3 years |
| 30 min | SF7 | 10.0 years | 2.1 years |
| 30 min | SF10 | 7.4 years | 1.9 years |

What to do:

- Keep the Heltec board for the bench rig and the pilot. Say "about 3 years at hourly captures" for the pilot.
- For the production node, move to an nRF52840 or STM32WL (the STM32WL has the LoRa radio built in) to reach the
  10-year figure, and measure sleep current with a power profiler before claiming it.
- Use a bobbin Li-SOCl2 cell (ER26500 or ER34615 class) with a hybrid layer capacitor (HLC) or a small supercapacitor
  across it. Bobbin cells cannot deliver the 120 mA LoRa transmit pulse without the voltage sagging; the capacitor
  supplies the pulse. Spiral-wound cells deliver the pulse but lose capacity faster.
- Show battery voltage under load (already in the 45-byte packet) on the Kit status page, and raise a "replace battery
  in about N months" alert, not a dead node.

### 1.3 Mounting decides what the sensor can hear

The IIS3DWB is flat to about 6 kHz. Early bearing faults show up first in the 2 to 6 kHz band (the envelope and
high-frequency checks in `kaan/gateway/diagnose.py` rely on it). How the node is fixed to the motor sets the
mounted resonance, and everything above that resonance is lost or distorted:

| Mounting | Usable to about | Verdict |
|---|---|---|
| Tapped stud on a spot-faced pad | 7 kHz or more | Best; needs a drilled hole |
| Epoxy-bonded steel pad, node screwed to the pad | 5 to 7 kHz | **Recommended default**: no drilling into the motor |
| Flat magnet on a flat surface | 2 to 3 kHz | Loses most of the bearing band |
| Two-pole magnet on a curved fin | under 1 kHz | Do not use |
| Cable tie or strap | a few hundred Hz | Do not use |

The software already catches a node that has come loose (very low high-frequency energy while the motor's meter says
it is running; see `kaan/gateway/commission.py`). It cannot recover a band the mount never passed. The installer's
kit should carry epoxy pads (Loctite 330 or a two-part metal epoxy) and a mounting guide: bearing housing, load zone,
as close to the bearing as possible, never on a fin or the fan cowl.

### 1.4 Heat, enclosure and wake-up

- Electronics and cell rated to 85 C. Use a short stand-off bracket (10 to 15 mm, aluminium or steel) so the
  enclosure sits off the motor skin while the sensor still has a stiff path to the bearing housing.
- IP65 enclosure in polycarbonate or glass-filled nylon, not metal: a metal box would block the 865 MHz signal.
  UV-stabilised if the motor is outdoors (cooling towers).
- Add a reed switch so the installer wakes or pairs a node with a magnet, without opening a sealed box.
  The installer page then shows the node as soon as the first packet arrives.
- Add a bearing temperature probe. Today the firmware reports the IIS3DWB die temperature
  (`firmware/health_node/src/main.cpp`, `TODO(bench)`), which reads the inside of the box, not the bearing.
  A DS18B20 in a stainless sleeve or a 10 k NTC bonded to the bearing housing costs under Rs 150.

## 2. Panel energy node

### 2.1 Use voltage-output CTs (safety)

The firmware's starting gain is for an SCT-013-000: a current-output CT (100 A : 50 mA) with the burden resistor on
the meter board. If its plug is pulled while the motor runs, the open secondary can rise to hundreds of volts. An
electrician working in a live MCC will unplug things.

Fix: use voltage-output CTs, which have the burden inside the CT:

- SCT-013 voltage-output variants (1 V output, up to 60 A) for small motors, about the same price as the -000.
- 333 mV split-core CTs for motors above 60 A full load (the 37 kW compressor at 415 V is about 65 A).
- Change the ATM90E32 current gain per CT type. The site file already stores `ct_amps` per motor, and the installer
  page already flags a CT that is too small or too large for the motor; add a CT type field next to it.

### 2.2 Voltage reference: fused, isolated, three-phase

The CircuitSetup 6-channel board takes its voltage reference from a 9 V AC wall transformer on one phase. In a
three-phase MCC:

- Take each phase through a DIN-rail fuse holder (2 A) into a small DIN-rail voltage transformer (230 V to 9 V
  or similar). Never tie the meter board directly to the bus.
- Wire all three phases so each ATM90E32 phase input has its own phase voltage. With one phase only, power factor
  and active power on the other two phases are wrong by the phase angle; this is exactly the "wrong phase" fault
  the installer page flags.
- Phase to neutral, not phase to phase: the installer page already flags readings above 360 V as a phase-to-phase tap.

### 2.3 Getting a signal out of a steel MCC

A closed steel panel is close to a Faraday cage. A PCB antenna inside will work on the bench and fail in the field.

- Panel node: bulkhead SMA on the panel door or roof with a short low-loss cable to a small external Wi-Fi
  antenna. Check the signal on the installer page before signing off (it already shows signal bars for health nodes;
  add the panel node's Wi-Fi RSSI to its heartbeat).
- Power it from a DIN-rail 5 V supply (Mean Well HDR-15-5 class) on its own fuse, not a phone charger.

### 2.4 Where the CT goes

- **VFD motors:** CT on the supply side of the drive. On the motor side the current is PWM at a variable
  frequency, and the ATM90E32 expects 50 Hz. Supply-side energy includes the drive's losses, which is what the
  factory pays for anyway.
- **Star-delta starters:** CT on the incoming line before the starter, not on a winding lead. A winding lead carries
  only 1/sqrt(3) of the line current and the readings would be 42% low.
- **Soft starters:** supply side, or after the bypass contactor.

Add these three rules to the installer page's help text and to the printed install guide.

## 3. Gateway

| Change | Why | Who notices |
|---|---|---|
| DS3231 real-time clock with a coin cell | After a power cut the gateway boots with no internet and no time. `kaan/gateway/clock.py` now detects and records a clock jump, but cannot invent the time | Auditor: the ledger must have the right dates |
| Small DC UPS (12 V, 30 to 60 min) | Power cuts are common; the gateway should ride through them and log what the meters saw on battery | Owner, auditor |
| Read-only root file system, data on a USB SSD | SD cards wear out under a database that writes every minute | Owner: no dead box after a year |
| LoRa antenna mounted high, outside metal | The receiver sits in an office; motors are spread across the floor | Technician |
| Wi-Fi access point range checked to every panel | Panel nodes send over the gateway's own Wi-Fi | Installer |
| 4G Cat-1 modem (Quectel EC200U class) instead of SIM800 | 2G is being switched off by some Indian operators; test SMS on the site's own SIM before handover | Supervisor, owner |

The `--modem` option in `run_gateway.py` speaks standard AT commands in text mode, which the EC200U supports.

## What it does to the price

Our estimates per 15-motor kit (6 health nodes, 3 panel nodes, 1 gateway):

| Part | Each | Count | Added |
|---|---|---|---|
| Health node: epoxy pad and stand-off, IP65 plastic box and gland, reed switch, temperature probe, HLC, power path without charger | Rs 600-1,200 | 6 | Rs 3,600-7,200 |
| Panel node: voltage-output or 333 mV CTs (difference only), fused three-phase voltage transformers, external antenna, DIN supply | Rs 3,200-6,700 | 3 | Rs 9,600-20,100 |
| Gateway: DS3231, DC UPS, USB SSD, LoRa antenna and cable, 4G modem (difference over 2G) | Rs 4,500-8,500 | 1 | Rs 4,500-8,500 |
| **Total added** | | | **Rs 17,700-35,800** |

Hardware moves from Rs 30,000-54,000 to about Rs 48,000-90,000. With installation and commissioning
(Rs 30,000-46,000) the cost to deliver one kit is about Rs 0.78-1.36 lakh, against a price of Rs 0.6-1.0 lakh in
the current deck. Options for the team:

1. Raise the kit price to about Rs 0.8-1.4 lakh. Payback stays under a year in the moderate case.
2. Keep the price and recover the difference through the subscription over the first year.
3. Cut the commissioning cost: the installer page, switch test and printed labels are meant to make a 15-motor
   install a one-day job for one electrician and one helper.

This is a team decision. The deck and `submission/PHASE2_FORM_ANSWERS.md` still show the old figures.

## Bench checks to add

On top of the list in the README ("Firmware and bench bring-up"):

- Sleep current of the health node with a power profiler, with the OLED and USB-serial chip off.
- Mounted frequency response: tap test (or shaker) on stud, epoxy pad and magnet, compare spectra up to 6 kHz.
- Panel node inside a closed MCC: Wi-Fi RSSI with the PCB antenna and with the external antenna.
- CT plug pulled under load with the voltage-output CT: no voltage on the open plug.
- Power cut test: gateway on UPS, then fully off, then back on with no internet; check the clock and the ledger.
- SMS from the EC200U on the factory's operator, in English, Hindi and Tamil.
