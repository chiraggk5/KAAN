// KAAN panel energy node - prototype firmware.
//
// STATUS: NOT YET COMPILED OR FLASHED. Written against the CircuitSetup ATM90E32 Arduino library
// and the board layout of the CircuitSetup 6-channel ESP32 energy meter (two ATM90E32 ICs, six CT
// inputs, one voltage reference). Gains below are starting values: the prototype gate is kW within
// +-2 % of a reference meter, so every channel must be calibrated (see README, "Bench bring-up").
//
// SAFETY: this node sits inside a starter / MCC panel. It is fitted de-energised by a licensed
// electrician (CEA Safety Regulations 2023). It only measures: it has no output that can start or
// stop a motor.
//
// What it does
//   * one clip-on CT per motor, on the phase that carries the voltage tap
//   * every second: read signed active power, power factor, voltage and current of all six inputs
//   * every 10 seconds: POST the averages to the gateway  ->  POST /ingest/energy
//   * if the gateway is unreachable, keep the last 10 minutes and send them with their age
//
// The node does NOT know which motor is on which input. It reports "PN-A input 3" and the gateway's
// site file says that input is cooling pump W1. Re-wiring a panel, or fixing a mix-up found on
// install day, is then an edit on the gateway, not a re-flash on a ladder.
//
// Readings are sent signed and raw on purpose. A CT clipped on backwards reads negative power; a CT
// on a different phase from the voltage tap reads a power factor that makes no sense for a motor.
// The sign of reactive power separates the two: a reversed CT flips both P and Q, a wrong-phase CT
// turns the angle by 120 degrees. The gateway's commissioning page uses this to say what to fix.

#include <Arduino.h>
#include <ATM90E32.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <WiFi.h>

// ---------------------------------------------------------------- site configuration
static const char *NODE_ID = "PN-A";                       // printed on the enclosure label; the gateway maps its inputs
static const char *WIFI_SSID = "KAAN-GATEWAY";            // the gateway's own access point: no internet needed
static const char *WIFI_PASS = "change-me-at-install";
static const char *GATEWAY_URL = "http://192.168.4.1:8000/ingest/energy";

// ---------------------------------------------------------------- metering ICs
static const int CS_IC[2] = {5, 4};                       // CircuitSetup 6-channel meter: inputs 0-2 on IC 0, 3-5 on IC 1
static const unsigned short LINE_FREQ = 389;              // 50 Hz
static const unsigned short PGA_GAIN = 21;                // 2x
static const unsigned short VOLTAGE_GAIN = 7305;          // STARTING VALUE: calibrate against a reference meter
static const unsigned short CT_GAIN = 27961;              // STARTING VALUE for a 100 A : 50 mA CT (SCT-013-000)
static const size_t N_CH = 6;

ATM90E32 ic[2];

// ---------------------------------------------------------------- averaging and the offline buffer
static const uint32_t SEND_EVERY_MS = 10000;
struct Batch { uint32_t at_ms; float w[N_CH]; float var[N_CH]; float pf[N_CH]; float v[N_CH]; float a[N_CH]; };
static const size_t BUF_N = 60;                           // 10 minutes of 10-second batches
static Batch ring[BUF_N];
static size_t head = 0, count = 0;
static double sumW[N_CH], sumQ[N_CH], sumPf[N_CH], sumV[N_CH], sumA[N_CH];
static uint32_t nSamples = 0, lastSample = 0, lastSend = 0;

static void readInput(size_t ch, float &w, float &q, float &pf, float &v, float &a) {
    ATM90E32 &m = ic[ch / 3];
    switch (ch % 3) {
        case 0: w = m.GetActivePowerA(); q = m.GetReactivePowerA(); pf = m.GetPowerFactorA(); v = m.GetLineVoltageA(); a = m.GetLineCurrentA(); break;
        case 1: w = m.GetActivePowerB(); q = m.GetReactivePowerB(); pf = m.GetPowerFactorB(); v = m.GetLineVoltageB(); a = m.GetLineCurrentB(); break;
        default: w = m.GetActivePowerC(); q = m.GetReactivePowerC(); pf = m.GetPowerFactorC(); v = m.GetLineVoltageC(); a = m.GetLineCurrentC(); break;
    }
}

static void connectWifi() {
    if (WiFi.status() == WL_CONNECTED) return;
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    for (int i = 0; i < 20 && WiFi.status() != WL_CONNECTED; i++) delay(250);
}

static bool post(const Batch &b) {
    String body = "{\"node\":\"" + String(NODE_ID) + "\",\"readings\":[";
    float age = (millis() - b.at_ms) / 1000.0f;
    for (size_t i = 0; i < N_CH; i++) {
        if (i) body += ',';
        body += "{\"ch\":" + String((int)i) + ",\"w\":" + String(b.w[i], 1) + ",\"var\":" + String(b.var[i], 1) + ",\"pf\":" + String(b.pf[i], 3)
              + ",\"v\":" + String(b.v[i], 1) + ",\"a\":" + String(b.a[i], 2) + ",\"age_s\":" + String(age, 0) + "}";
    }
    body += "]}";
    HTTPClient http;
    http.setTimeout(3000);
    if (!http.begin(GATEWAY_URL)) return false;
    http.addHeader("Content-Type", "application/json");
    int code = http.POST(body);
    http.end();
    return code == 200;
}

void setup() {
    Serial.begin(115200);
    SPI.begin();
    for (int i = 0; i < 2; i++) ic[i].begin(CS_IC[i], LINE_FREQ, PGA_GAIN, VOLTAGE_GAIN, CT_GAIN, CT_GAIN, CT_GAIN);
    connectWifi();
    lastSample = lastSend = millis();
}

void loop() {
    uint32_t now = millis();
    if (now - lastSample >= 1000) {
        lastSample = now;
        for (size_t i = 0; i < N_CH; i++) {
            float w, q, pf, v, a;
            readInput(i, w, q, pf, v, a);
            sumW[i] += w; sumQ[i] += q; sumPf[i] += pf; sumV[i] += v; sumA[i] += a;
        }
        nSamples++;
    }
    if (now - lastSend >= SEND_EVERY_MS && nSamples > 0) {
        lastSend = now;
        Batch &b = ring[(head + count) % BUF_N];
        if (count == BUF_N) head = (head + 1) % BUF_N; else count++;      // full: drop the oldest
        b.at_ms = now;
        for (size_t i = 0; i < N_CH; i++) {
            b.w[i] = (float)(sumW[i] / nSamples);
            b.var[i] = (float)(sumQ[i] / nSamples);
            b.pf[i] = (float)(sumPf[i] / nSamples);
            b.v[i] = (float)(sumV[i] / nSamples);
            b.a[i] = (float)(sumA[i] / nSamples);
            sumW[i] = sumQ[i] = sumPf[i] = sumV[i] = sumA[i] = 0;
        }
        nSamples = 0;
        connectWifi();
        while (count > 0 && WiFi.status() == WL_CONNECTED && post(ring[head])) {   // oldest first
            head = (head + 1) % BUF_N;
            count--;
        }
        // the installer's serial monitor: one line per send, so a reversed CT shows as a minus sign
        Serial.printf("%s in0 %.0f W %.2f A pf %.2f | %u batch(es) waiting\n", NODE_ID, b.w[0], b.a[0], b.pf[0], (unsigned)count);
    }
    delay(5);
}
