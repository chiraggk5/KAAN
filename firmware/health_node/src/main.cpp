// KAAN motor health node - prototype firmware.
//
// STATUS: NOT YET COMPILED OR FLASHED. Written against the IIS3DWB datasheet (DS12569) and the
// RadioLib API. The signal processing it calls (firmware/common) IS tested on a PC against the
// Python reference; everything in this file (pins, register writes, radio settings, sleep) still
// has to be brought up on the bench rig.
//
// One wake-up:
//   1. switch on the sensor rail, configure the IIS3DWB (26.667 kHz, +-8 g, FIFO continuous)
//   2. stream 53,760 samples (2.016 s) of the chosen axis through kaan_dsp
//   3. read temperature and battery, build the 45-byte packet, send it once over LoRa
//   4. deep sleep until the next capture
//
// Hardware assumed: Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262) + IIS3DWB breakout.
// A production node would use a lower-power MCU (nRF52840 / STM32WL); the code in
// firmware/common is plain C99 and moves across unchanged.

#include <Arduino.h>
#include <RadioLib.h>
#include <SPI.h>

extern "C" {
#include "kaan_dsp.h"
#include "kaan_packet.h"
}

// ---------------------------------------------------------------- per-node configuration
// Set at install time for the motor this node is strapped to (see kaan/bearing.py for orders).
static const uint16_t NODE_ID = 103;                  // gateway maps 101.. to the critical motors in order
static const kaan_cfg_t MOTOR = {
    1460.0f / 60.0f,                                  // rated speed, Hz (cooling pump W1, 1460 rpm)
    3.6071f, 5.3930f, 2.4205f, 0.4008f                // BPFO, BPFI, BSF, FTF orders of a 6208 bearing
};
static const uint32_t CAPTURE_EVERY_S = 600;          // 10 min; 3600 gives the longest battery life
static const float RUNNING_MIN_VEL = 0.15f;           // mm/s RMS below which the motor is taken as stopped
static const float RUNNING_MIN_ACC = 0.012f;          // g RMS (the sensor's own noise is about 0.006 g)
static const uint8_t SENSE_AXIS = 2;                  // 0 = X, 1 = Y, 2 = Z: the axis pointing into the bearing housing

// ---------------------------------------------------------------- pins (Heltec V3)
static const int LORA_NSS = 8, LORA_DIO1 = 14, LORA_RST = 12, LORA_BUSY = 13;   // on-board SX1262
static const int PIN_VEXT = 36;                       // LOW switches the Vext rail on: powers the sensor
static const int PIN_BAT_ADC = 1, PIN_BAT_CTRL = 37;  // battery divider (390k / 100k), enabled by LOW
static const int IIS_SCK = 5, IIS_MISO = 6, IIS_MOSI = 7, IIS_CS = 4;           // second SPI bus

// ---------------------------------------------------------------- LoRa (IN865, point to point)
static const float LORA_MHZ = 865.4025f;              // an IN865 channel; licence-exempt 865-867 MHz
static const float LORA_BW_KHZ = 125.0f;
static const uint8_t LORA_SF = 9, LORA_CR = 5;
static const int8_t LORA_DBM = 14;

// ---------------------------------------------------------------- IIS3DWB registers
static const uint8_t REG_FIFO_CTRL3 = 0x09, REG_FIFO_CTRL4 = 0x0A, REG_WHO_AM_I = 0x0F, REG_CTRL1_XL = 0x10,
                     REG_CTRL3_C = 0x12, REG_CTRL4_C = 0x13, REG_CTRL6_C = 0x15, REG_OUT_TEMP_L = 0x20,
                     REG_FIFO_STATUS1 = 0x3A, REG_FIFO_DATA_OUT_TAG = 0x78;
static const uint8_t WHO_AM_I_VALUE = 0x7B;
static const float G_PER_LSB = 0.000244f;             // +-8 g range
static const uint8_t TAG_ACCEL = 0x02;

SPIClass iisSpi(HSPI);
SX1262 radio = new Module(LORA_NSS, LORA_DIO1, LORA_RST, LORA_BUSY);
static kaan_dsp_t dsp;                                // about 96 kB, lives in .bss
RTC_DATA_ATTR static uint16_t seq = 0;                // survives deep sleep

static void iisWrite(uint8_t reg, uint8_t val) {
    iisSpi.beginTransaction(SPISettings(8000000, MSBFIRST, SPI_MODE3));
    digitalWrite(IIS_CS, LOW);
    iisSpi.transfer(reg & 0x7F);
    iisSpi.transfer(val);
    digitalWrite(IIS_CS, HIGH);
    iisSpi.endTransaction();
}

static void iisRead(uint8_t reg, uint8_t *buf, size_t n) {
    iisSpi.beginTransaction(SPISettings(8000000, MSBFIRST, SPI_MODE3));
    digitalWrite(IIS_CS, LOW);
    iisSpi.transfer(reg | 0x80);
    iisSpi.transferBytes(nullptr, buf, n);
    digitalWrite(IIS_CS, HIGH);
    iisSpi.endTransaction();
}

static bool iisBegin() {
    uint8_t id = 0;
    iisRead(REG_WHO_AM_I, &id, 1);
    if (id != WHO_AM_I_VALUE) return false;
    iisWrite(REG_CTRL3_C, 0x01);                      // software reset
    delay(10);
    iisWrite(REG_CTRL3_C, 0x44);                      // block data update, register auto-increment
    iisWrite(REG_CTRL4_C, 0x04);                      // SPI only
    iisWrite(REG_CTRL6_C, 0x00);                      // all three axes
    iisWrite(REG_FIFO_CTRL3, 0x0A);                   // batch the accelerometer at 26.667 kHz
    iisWrite(REG_CTRL1_XL, 0xAC);                     // accelerometer on, +-8 g
    delay(20);                                        // settle
    iisWrite(REG_FIFO_CTRL4, 0x00);                   // bypass: empty the FIFO
    iisWrite(REG_FIFO_CTRL4, 0x06);                   // continuous mode
    return true;
}

// Stream one capture through the DSP. Returns false if the FIFO overran (samples were lost).
static bool capture() {
    static uint8_t buf[7 * 256];
    static float block[256];
    uint32_t got = 0;
    const uint32_t deadline = millis() + 4000;
    while (got < KAAN_CAPTURE_N) {
        if (millis() > deadline) return false;
        uint8_t st[2];
        iisRead(REG_FIFO_STATUS1, st, 2);
        if (st[1] & 0x40) return false;               // FIFO_OVR_IA: we were too slow
        uint16_t words = ((uint16_t)(st[1] & 0x03) << 8) | st[0];
        if (words == 0) continue;
        if (words > 256) words = 256;
        iisRead(REG_FIFO_DATA_OUT_TAG, buf, 7u * words);
        uint16_t n = 0;
        for (uint16_t i = 0; i < words; i++) {
            const uint8_t *w = buf + 7u * i;
            if ((w[0] >> 3) != TAG_ACCEL) continue;
            int16_t raw = (int16_t)((uint16_t)w[1 + 2 * SENSE_AXIS] | ((uint16_t)w[2 + 2 * SENSE_AXIS] << 8));
            block[n++] = (float)raw * G_PER_LSB;
        }
        kaan_dsp_push(&dsp, block, n);
        got += n;
    }
    return true;
}

static float readTemperatureC() {
    // The IIS3DWB's own die temperature stands in for the bearing probe until the probe is wired.
    // TODO(bench): read the housing probe (NTC or DS18B20) instead.
    uint8_t t[2];
    iisRead(REG_OUT_TEMP_L, t, 2);
    return 25.0f + (float)(int16_t)((uint16_t)t[0] | ((uint16_t)t[1] << 8)) / 256.0f;
}

static uint16_t readBatteryMv() {
    pinMode(PIN_BAT_CTRL, OUTPUT);
    digitalWrite(PIN_BAT_CTRL, LOW);
    delay(5);
    uint32_t mv = analogReadMilliVolts(PIN_BAT_ADC);
    digitalWrite(PIN_BAT_CTRL, HIGH);
    return (uint16_t)(mv * 49 / 10);                  // (390k + 100k) / 100k divider
}

static void sleepUntilNextCapture() {
    radio.sleep();
    digitalWrite(PIN_VEXT, HIGH);                     // sensor rail off
    esp_sleep_enable_timer_wakeup((uint64_t)CAPTURE_EVERY_S * 1000000ULL);
    esp_deep_sleep_start();
}

void setup() {
    Serial.begin(115200);
    pinMode(PIN_VEXT, OUTPUT);
    digitalWrite(PIN_VEXT, LOW);                      // sensor rail on
    pinMode(IIS_CS, OUTPUT);
    digitalWrite(IIS_CS, HIGH);
    delay(15);                                        // IIS3DWB boot time
    iisSpi.begin(IIS_SCK, IIS_MISO, IIS_MOSI, IIS_CS);

    uint16_t flags = 0;
    kaan_features_t feat;
    const kaan_features_t *fp = nullptr;
    float tempC = 0.0f;

    kaan_dsp_init(&dsp, &MOTOR);
    bool ok = iisBegin() && capture();
    if (!ok) {                                        // one retry: a FIFO overrun is usually a one-off
        kaan_dsp_init(&dsp, &MOTOR);
        ok = iisBegin() && capture();
    }
    if (ok && kaan_dsp_finish(&dsp, &feat) == 0) {
        tempC = readTemperatureC();
        if (feat.vel_rms >= RUNNING_MIN_VEL && feat.acc_rms >= RUNNING_MIN_ACC) {
            flags |= KAAN_FLAG_RUNNING;
            fp = &feat;
        }                                             // motor stopped: send a heartbeat with no features
    } else {
        flags |= KAAN_FLAG_SENSOR_FAULT;
    }
    iisWrite(REG_CTRL1_XL, 0x00);                     // accelerometer off before the rail drops

    uint16_t mv = readBatteryMv();
    if (mv < 3300) flags |= KAAN_FLAG_LOW_BATTERY;

    uint8_t pkt[KAAN_PACKET_SIZE];
    kaan_packet_encode(pkt, NODE_ID, KAAN_T_UNKNOWN, ++seq, mv, tempC, fp, flags);

    // preamble 8, private sync word, TCXO at 1.8 V (Heltec V3), DC-DC regulator
    int st = radio.begin(LORA_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, LORA_DBM, 8, 1.8, false);
    if (st == RADIOLIB_ERR_NONE) {
        radio.setDio2AsRfSwitch(true);
        st = radio.transmit(pkt, KAAN_PACKET_SIZE);
    }
    Serial.printf("node %u seq %u flags 0x%04x vel %.2f mm/s bpfo %.1f tx %d\n", NODE_ID, seq, flags,
                  fp ? feat.vel_rms : 0.0f, fp ? feat.bpfo : 0.0f, st);
    Serial.flush();
    sleepUntilNextCapture();
}

void loop() {}                                        // never reached: every wake-up runs setup() once
