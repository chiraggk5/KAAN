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
//   * every second: read active power and power factor of each channel
//   * every 10 seconds: POST the average to the gateway  ->  POST /ingest/energy
//   * if the gateway is unreachable, keep the last 10 minutes and send them with their age
//
// One CT per motor assumes a balanced three-phase load: motor kW = 3 x the metered phase.
// Large or critical motors get three CTs (set phases = 1 and give each phase its own channel).

#include <Arduino.h>
#include <ATM90E32.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <WiFi.h>

// ---------------------------------------------------------------- site configuration
static const char *WIFI_SSID = "KAAN-GATEWAY";            // the gateway's own access point: no internet needed
static const char *WIFI_PASS = "change-me-at-install";
static const char *GATEWAY_URL = "http://192.168.4.1:8000/ingest/energy";

struct Channel {
    const char *asset_id;     // must match the gateway's asset id
    uint8_t ic;               // 0 or 1: which ATM90E32
    uint8_t ct;               // 0, 1, 2: input A, B, C of that IC
    float phases;             // 3 = one CT, balanced load assumed; 1 = this channel is one phase of three
};

// Panel node PN-A of the demo site: the utilities panel.
static const Channel CHANNELS[] = {
    {"C1", 0, 0, 3.0f}, {"C2", 0, 1, 3.0f}, {"W1", 0, 2, 3.0f},
    {"W2", 1, 0, 3.0f}, {"F1", 1, 1, 3.0f},
};
static const size_t N_CH = sizeof(CHANNELS) / sizeof(CHANNELS[0]);

// ---------------------------------------------------------------- metering ICs
static const int CS_IC[2] = {5, 4};                       // CircuitSetup 6-channel meter
static const unsigned short LINE_FREQ = 389;              // 50 Hz
static const unsigned short PGA_GAIN = 21;                // 2x
static const unsigned short VOLTAGE_GAIN = 7305;          // STARTING VALUE: calibrate against a reference meter
static const unsigned short CT_GAIN = 27961;              // STARTING VALUE for a 100 A : 50 mA CT (SCT-013-000)

ATM90E32 ic[2];

// ---------------------------------------------------------------- averaging and the offline buffer
static const uint32_t SEND_EVERY_MS = 10000;
struct Batch { uint32_t at_ms; float kw[N_CH]; float pf[N_CH]; };
static const size_t BUF_N = 60;                           // 10 minutes of 10-second batches
static Batch ring[BUF_N];
static size_t head = 0, count = 0;
static double sumKw[N_CH], sumPf[N_CH];
static uint32_t nSamples = 0, lastSample = 0, lastSend = 0;

static void readChannel(const Channel &c, float &kw, float &pf) {
    ATM90E32 &m = ic[c.ic];
    double w = 0, f = 0;
    switch (c.ct) {
        case 0: w = m.GetActivePowerA(); f = m.GetPowerFactorA(); break;
        case 1: w = m.GetActivePowerB(); f = m.GetPowerFactorB(); break;
        default: w = m.GetActivePowerC(); f = m.GetPowerFactorC(); break;
    }
    kw = (float)(fabs(w) * c.phases / 1000.0);            // a CT clipped on backwards reads negative
    pf = (float)fabs(f);
}

static void connectWifi() {
    if (WiFi.status() == WL_CONNECTED) return;
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    for (int i = 0; i < 20 && WiFi.status() != WL_CONNECTED; i++) delay(250);
}

static bool post(const Batch &b) {
    String body = "{\"readings\":[";
    float age = (millis() - b.at_ms) / 1000.0f;
    for (size_t i = 0; i < N_CH; i++) {
        if (i) body += ',';
        body += "{\"asset_id\":\"" + String(CHANNELS[i].asset_id) + "\",\"kw\":" + String(b.kw[i], 3)
              + ",\"pf\":" + String(b.pf[i], 3) + ",\"age_s\":" + String(age, 0) + "}";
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
            float kw, pf;
            readChannel(CHANNELS[i], kw, pf);
            sumKw[i] += kw;
            sumPf[i] += pf;
        }
        nSamples++;
    }
    if (now - lastSend >= SEND_EVERY_MS && nSamples > 0) {
        lastSend = now;
        Batch &b = ring[(head + count) % BUF_N];
        if (count == BUF_N) head = (head + 1) % BUF_N; else count++;      // full: drop the oldest
        b.at_ms = now;
        for (size_t i = 0; i < N_CH; i++) {
            b.kw[i] = (float)(sumKw[i] / nSamples);
            b.pf[i] = (float)(sumPf[i] / nSamples);
            sumKw[i] = sumPf[i] = 0;
        }
        nSamples = 0;
        connectWifi();
        while (count > 0 && WiFi.status() == WL_CONNECTED && post(ring[head])) {   // oldest first
            head = (head + 1) % BUF_N;
            count--;
        }
        Serial.printf("%s %.2f kW, %u batch(es) waiting\n", CHANNELS[0].asset_id, b.kw[0], (unsigned)count);
    }
    delay(5);
}
