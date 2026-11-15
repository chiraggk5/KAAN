// Stand-in for RadioLib (see Arduino.h in this folder for what this is and is not).
#pragma once
#include <stddef.h>
#include <stdint.h>

#define RADIOLIB_ERR_NONE 0
#define RADIOLIB_SX126X_SYNC_WORD_PRIVATE 0x12

class Module {
public:
    Module(int cs, int irq, int rst, int busy);
};

class SX1262 {
public:
    SX1262(Module *m);
    int16_t begin(float freq, float bw, uint8_t sf, uint8_t cr, uint8_t syncWord, int8_t power, uint16_t preamble,
                  float tcxoVoltage, bool useRegulatorLDO);
    int16_t setDio2AsRfSwitch(bool enable);
    int16_t transmit(const uint8_t *data, size_t len);
    int16_t sleep();
    void setPacketReceivedAction(void (*fn)(void));
    int16_t startReceive();
    size_t getPacketLength();
    int16_t readData(uint8_t *data, size_t len);
    float getRSSI();
    float getSNR();
};
