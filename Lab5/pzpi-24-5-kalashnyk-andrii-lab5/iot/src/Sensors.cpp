#include "Sensors.h"

#include <Arduino.h>

#include "Calibration.h"
#include "QualityControl.h"
#include "config.h"

constexpr int64_t CONVERSION_MS = 800;  // 12 біт: 750 мс і невеликий запас
constexpr float POWER_ON_VALUE = 85;    // DS18B20 ще не завершив перше перетворення
constexpr uint32_t ECHO_TIMEOUT_US = 30000;

Sensors::Sensors() : oneWire_(pins::TEMPERATURE), dallas_(&oneWire_) {}

void Sensors::begin() {
    pinMode(pins::LEVEL_TRIG, OUTPUT);
    pinMode(pins::LEVEL_ECHO, INPUT);
    pinMode(pins::LEAK, INPUT);
    digitalWrite(pins::LEVEL_TRIG, LOW);
    dallas_.begin();
    dallas_.setResolution(12);
    dallas_.setWaitForConversion(false);
}

void Sensors::start(int64_t nowMs) {
    busy_ = true;
    attempt_ = 1;
    requestTemperature(nowMs);
}

void Sensors::requestTemperature(int64_t nowMs) {
    dallas_.requestTemperatures();
    readyAtMs_ = nowMs + CONVERSION_MS;
}

bool Sensors::update(int64_t nowMs) {
    if (!busy_ || nowMs < readyAtMs_) return false;

    float value = dallas_.getTempCByIndex(0);
    // Нижче −55 °C датчик не вимірює: бібліотека так позначає обрив і замикання
    bool failed = !(value >= -55);
    if ((failed || value == POWER_ON_VALUE) && attempt_ < config::SENSOR_ATTEMPTS) {
        attempt_++;
        requestTemperature(nowMs);
        return false;
    }
    temperature_ = failed ? quality::TEMP_FAULT_CODE : value;
    ph_ = readPh();
    level_ = readLevel();
    busy_ = false;
    return true;
}

float Sensors::readPh() {
    constexpr int SAMPLES = 16;
    float result = quality::FAULT_CODE;
    for (int i = 0; i < config::SENSOR_ATTEMPTS && result == quality::FAULT_CODE; i++) {
        uint32_t sum = 0;
        for (int s = 0; s < SAMPLES; s++) sum += analogRead(pins::PH);
        result = calibration::phRawFromVoltage(static_cast<float>(sum) / SAMPLES / 4095.0f * 3.3f);
    }
    return result;
}

float Sensors::readLevel() {
    float result = quality::FAULT_CODE;
    for (int i = 0; i < config::SENSOR_ATTEMPTS && result == quality::FAULT_CODE; i++) {
        if (i > 0) delay(60);  // попередня луна має згаснути
        digitalWrite(pins::LEVEL_TRIG, HIGH);
        delayMicroseconds(10);
        digitalWrite(pins::LEVEL_TRIG, LOW);
        // Без луни pulseIn повертає 0, і це теж код несправності
        uint32_t echoUs = pulseIn(pins::LEVEL_ECHO, HIGH, ECHO_TIMEOUT_US);
        result = calibration::levelFromDistance(static_cast<float>(echoUs) / 58.0f);
    }
    return result;
}

void Sensors::pollLeak() {
    bool wet = digitalRead(pins::LEAK) == HIGH;
    leakSamples_ = wet == leak_ ? 0 : leakSamples_ + 1;
    if (leakSamples_ >= config::LEAK_SAMPLES) {
        leak_ = wet;
        leakSamples_ = 0;
    }
}
