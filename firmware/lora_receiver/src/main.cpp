// KAAN LoRa receiver for the gateway - prototype firmware.
//
// STATUS: NOT YET COMPILED OR FLASHED.
//
// A Heltec WiFi LoRa 32 V3 on the gateway's USB port. It listens on the health nodes' channel and
// prints each 45-byte packet as one line:   KAAN <90 hex characters> <rssi dBm> <snr dB>
// tools/lora_bridge.py reads those lines and posts the packets to the gateway, which checks the CRC.
// Radio settings must match firmware/health_node/src/main.cpp.

#include <Arduino.h>
#include <RadioLib.h>

static const int LORA_NSS = 8, LORA_DIO1 = 14, LORA_RST = 12, LORA_BUSY = 13;
static const float LORA_MHZ = 865.4025f, LORA_BW_KHZ = 125.0f;
static const uint8_t LORA_SF = 9, LORA_CR = 5;
static const size_t PACKET_SIZE = 45;

SX1262 radio = new Module(LORA_NSS, LORA_DIO1, LORA_RST, LORA_BUSY);
static volatile bool gotPacket = false;

static void IRAM_ATTR onDio1() { gotPacket = true; }

void setup() {
    Serial.begin(115200);
    int st = radio.begin(LORA_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, 14, 8, 1.8, false);
    if (st != RADIOLIB_ERR_NONE) {
        Serial.printf("radio init failed: %d\n", st);
        while (true) delay(1000);
    }
    radio.setDio2AsRfSwitch(true);
    radio.setPacketReceivedAction(onDio1);
    radio.startReceive();
    Serial.println("KAAN receiver listening");
}

void loop() {
    if (!gotPacket) { delay(2); return; }
    gotPacket = false;
    uint8_t buf[64];
    size_t n = radio.getPacketLength();
    if (n == PACKET_SIZE && radio.readData(buf, n) == RADIOLIB_ERR_NONE) {
        Serial.print("KAAN ");
        for (size_t i = 0; i < n; i++) Serial.printf("%02x", buf[i]);
        Serial.printf(" %.0f %.1f\n", radio.getRSSI(), radio.getSNR());
    }
    radio.startReceive();
}
