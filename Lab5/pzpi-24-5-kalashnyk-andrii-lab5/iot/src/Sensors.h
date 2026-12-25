// Датчики вузла: DS18B20, модуль pH, HC-SR04, датчик протікання.
#pragma once

#include <DallasTemperature.h>
#include <OneWire.h>

#include <atomic>

class Sensors {
public:
    Sensors();
    void begin();

    // Перетворення DS18B20 триває 750 мс, тому вимірювання запускається,
    // а результат забирається пізніше через update().
    void start(int64_t nowMs);
    bool busy() const { return busy_; }
    // true один раз, коли всі показання готові.
    bool update(int64_t nowMs);

    float temperatureRaw() const { return temperature_; }
    float phRaw() const { return ph_; }
    float level() const { return level_; }

    // Викликається таймером, щоб мережевий запит не затримував виявлення протікання.
    void pollLeak();
    bool leak() const { return leak_; }

private:
    void requestTemperature(int64_t nowMs);
    static float readPh();
    static float readLevel();

    OneWire oneWire_;
    DallasTemperature dallas_;
    bool busy_ = false;
    int attempt_ = 0;
    int64_t readyAtMs_ = 0;
    float temperature_ = 0;
    float ph_ = 0;
    float level_ = 0;
    std::atomic<bool> leak_{false};
    int leakSamples_ = 0;
};
