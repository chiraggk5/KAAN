// Stand-in for the ESP32 HTTPClient library (see Arduino.h in this folder for what this is and is not).
#pragma once
#include "Arduino.h"

class HTTPClient {
public:
    void setTimeout(int ms);
    bool begin(const char *url);
    void addHeader(const char *name, const char *value);
    int POST(String body);
    void end();
};
