// Hand-written stand-in for the Arduino-ESP32 core: just enough declarations for a PC compiler to
// parse the KAAN sketches. It checks OUR code for syntax and type errors. It does NOT prove the
// real core or libraries have these exact signatures: only a PlatformIO build does that.
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define OUTPUT 1
#define INPUT 0
#define LOW 0
#define HIGH 1
#define MSBFIRST 1
#define SPI_MODE3 3
#define HSPI 1
#define RTC_DATA_ATTR
#define IRAM_ATTR

void pinMode(int pin, int mode);
void digitalWrite(int pin, int level);
void delay(unsigned long ms);
unsigned long millis();
uint32_t analogReadMilliVolts(int pin);
void esp_sleep_enable_timer_wakeup(uint64_t us);
void esp_deep_sleep_start();

class String {
public:
    String();
    String(const char *s);
    String(int v);
    String(float value, int decimals);
    String operator+(const String &o) const;
    String operator+(const char *o) const;
    String &operator+=(const String &o);
    String &operator+=(const char *o);
    String &operator+=(char c);
};
String operator+(const char *a, const String &b);

struct HardwareSerial {
    void begin(unsigned long baud);
    int printf(const char *fmt, ...);
    void print(const char *s);
    void println(const char *s);
    void flush();
};
extern HardwareSerial Serial;
