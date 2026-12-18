// Stand-in for the CircuitSetup ATM90E32 library (see Arduino.h in this folder for what this is and is not).
#pragma once

class ATM90E32 {
public:
    void begin(int cs, unsigned short lineFreq, unsigned short pgaGain, unsigned short voltageGain,
               unsigned short currentGainA, unsigned short currentGainB, unsigned short currentGainC);
    double GetActivePowerA();
    double GetActivePowerB();
    double GetActivePowerC();
    double GetPowerFactorA();
    double GetPowerFactorB();
    double GetPowerFactorC();
    double GetReactivePowerA();
    double GetReactivePowerB();
    double GetReactivePowerC();
    double GetLineVoltageA();
    double GetLineVoltageB();
    double GetLineVoltageC();
    double GetLineCurrentA();
    double GetLineCurrentB();
    double GetLineCurrentC();
};
