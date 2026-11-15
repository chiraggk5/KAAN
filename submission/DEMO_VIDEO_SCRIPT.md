# KAAN demo video: script and shot list (about 4 minutes)

The form asks for 3 to 5 minutes. This runs about 4:10 at a normal speaking pace.

## Before you record

1. In the project folder run `python run_demo.py`. The dashboard opens at http://localhost:8000 on Day 1.
2. Click **Controls** in the dark "Demo factory" strip, then **Pause**, so nothing moves until you start.
3. Browser at 100% zoom, window about 1366 x 900, bookmarks bar hidden. Close other tabs.
4. Open a second tab at `http://localhost:8000/phone.html?src=/%3Ftab%3Dalerts` for the phone view.
5. Open a terminal in the project folder, font large enough to read on video.
6. Record the screen with Windows Game Bar (Win + Alt + R), OBS, or the Clipchamp screen recorder. Record the voice at the same time or add it afterwards.
7. Do one silent rehearsal. The times below are for seed 7, the default; if you see slightly different clock times, say what is on the screen.

Say early, and keep on screen: **the factory is simulated**. The dark strip says so on every page.

## Shot list

| Time | On screen | Say |
|---|---|---|
| 0:00-0:25 | Deck slide 1, then slide 2 | "KAAN is a retrofit kit for small factories. A factory gets one electricity bill a month and cannot tell which motor ran it up, and it learns a bearing is failing when the motor stops. Nearly half of MSMEs are not online, so KAAN runs with no internet." |
| 0:25-0:45 | Architecture diagram | "Clip-on sensors in the starter panel measure each motor's power. A node strapped to the critical motors measures vibration. A small gateway in the office does the analysis and serves a phone dashboard. What you will see is the real gateway and dashboard. The factory behind it is a simulator, because we have not built the hardware yet." |
| 0:45-1:10 | Dashboard, Day 1. Click **1 h/s**. Watch the clock reach about 08:30, click **Pause**. Open the **Alerts** tab, expand **How to fix it** on the blower B1 alert. | "Day one. KAAN has no history of this factory, yet by half past eight it has flagged misalignment on the dust-collector blower, from the physics of the vibration alone. The technician gets one sentence and a fix card." |
| 1:10-1:30 | Click **Go to day 15** (takes about 20 seconds). While it runs, show the **Today** tab. | "For the first 14 days KAAN only listens, and learns what normal looks like for each motor. Nothing is changed in the factory, so this is an honest baseline." |
| 1:30-2:00 | Click **1 h/s**, pause at about 10:35 on Day 15 (the first break). **Alerts** tab. Switch to the phone tab; click **हिं**, then **த**. | "First tea break after the baseline. The line has stopped, but these motors are still running. Each alert says what it costs if it is left on. The same alert in Hindi, and in Tamil." |
| 2:00-2:20 | Back on the laptop tab, click **Add your name**, type a name, tap **Done, switched off** on one alert. | "The technician switches it off and taps Done. That is the first key. The second key is the meter: KAAN credits the saving only if it sees the motor actually stop within 15 minutes." |
| 2:20-2:55 | Click **6 h/s**, pause on Day 16 at about 15:00. **Alerts** tab: "Cooling pump W1: early bearing wear". Then **Motors** tab, click **W1**, scroll to the bearing chart. | "Day 16. A bearing on cooling pump W1 has started to wear. The overall vibration is still in the good zone, so a normal vibration check would pass it. KAAN looks at the bearing's own defect frequency and catches it early, with time to order the part." |
| 2:55-3:30 | Click **12 h/s**, pause around Day 26. **Today** tab, then **Savings** tab. Scroll through the ledger. | "Ten days later. This is the owner's view: rupees wasted, motor by motor, like an itemised bill, and rupees saved and proven. Every rupee here is a ledger row: an alert, a named person who acted, and a meter that confirmed it." |
| 3:30-3:50 | On **Savings**, click **Open the verification report**. Then the terminal: `python tools/modbus_read.py` | "An auditor or a lender gets this report and the ledger file, and can re-check every hash with a separate script. And EcoStruxure can read every motor from KAAN over read-only Modbus. KAAN never controls a motor." |
| 3:50-4:10 | Deck slide 11, then slide 3 | "Across 40 simulated factories, energy per unit fell 3 to 6 percent, and the ledger was within 7 percent of the true saving, where a before-and-after bill was off by more than 100 percent. All of this is simulation. The firmware is written but not yet flashed. The next step is the bench rig." |

## If something goes off script

- Missed the moment: click **Pause**, then use **1 min/s** to creep forward. You cannot go backwards; to start again, stop the server (Ctrl + C) and run `python run_demo.py` again.
- No bearing alert by Day 16 afternoon: click **Seed bearing fault on W1** in Controls and run at 1 h/s for about two and a half simulated hours.
- Want a cleaner picture: add `&strip=min` to the address to shrink the simulator strip, for example `http://localhost:8000/?tab=savings&strip=min`.

## Do not say

- "Tested in a factory", "deployed", or "pilot": none has happened.
- Any ledger accuracy better than 7%. The Phase 1 figure of 3.6 to 4.3% was not reproduced.
- That the hardware works. It is designed and coded; it has not been built.
