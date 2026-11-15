// Stand-in for the Arduino SPI library (see Arduino.h in this folder for what this is and is not).
#pragma once
#include <stdint.h>

struct SPISettings {
    SPISettings(uint32_t hz, int order, int mode);
};

class SPIClass {
public:
    SPIClass(int bus = 0);
    void begin();
    void begin(int sck, int miso, int mosi, int ss);
    void beginTransaction(SPISettings s);
    void endTransaction();
    uint8_t transfer(uint8_t b);
    void transferBytes(const uint8_t *out, uint8_t *in, uint32_t n);
};
extern SPIClass SPI;
