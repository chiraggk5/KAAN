// Stand-in for the ESP32 WiFi library (see Arduino.h in this folder for what this is and is not).
#pragma once

#define WL_CONNECTED 3
#define WIFI_STA 1

struct WiFiClass {
    void mode(int m);
    void begin(const char *ssid, const char *pass);
    int status();
};
extern WiFiClass WiFi;
