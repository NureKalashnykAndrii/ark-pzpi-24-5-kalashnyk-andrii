#include "Indicator.h"

#include <Arduino.h>

#include "config.h"

constexpr uint8_t BUZZER_CHANNEL = 0;
constexpr uint32_t BUZZER_HZ = 2000;
constexpr uint32_t BUZZER_HALF_DUTY = 512;  // половина періоду за 10 біт
constexpr int64_t BLINK_MS = 500;
constexpr int64_t NO_LINK_PERIOD_MS = 3000;
constexpr int64_t NO_LINK_FLASH_MS = 150;

void Indicator::begin() {
    pinMode(pins::LED_RED, OUTPUT);
    pinMode(pins::LED_GREEN, OUTPUT);
    pinMode(pins::LED_BLUE, OUTPUT);
    show(false, false, false);
    ledcSetup(BUZZER_CHANNEL, BUZZER_HZ, 10);
    ledcAttachPin(pins::BUZZER, BUZZER_CHANNEL);
    ledcWrite(BUZZER_CHANNEL, 0);
}

void Indicator::show(bool red, bool green, bool blue) {
    digitalWrite(pins::LED_RED, red);
    digitalWrite(pins::LED_GREEN, green);
    digitalWrite(pins::LED_BLUE, blue);
}

void Indicator::tick(int64_t nowMs, bool leak, ButtonAction hold) {
    bool phase = nowMs / BLINK_MS % 2 == 0;

    if (leak && !wasLeak_) muted_ = false;
    wasLeak_ = leak;
    bool sound = leak && !muted_ && phase;
    if (sound != sounding_) {
        ledcWrite(BUZZER_CHANNEL, sound ? BUZZER_HALF_DUTY : 0);
        sounding_ = sound;
    }

    // Підказка під час утримання кнопки: білий — перезавантаження, фіолетовий — заводські значення
    if (hold == ButtonAction::Reboot) return show(true, true, true);
    if (hold == ButtonAction::FactoryReset) return show(true, false, true);

    if (!linkOk_ && nowMs % NO_LINK_PERIOD_MS < NO_LINK_FLASH_MS) return show(false, false, true);
    if (leak) return show(phase, false, false);
    if (!hasState_) return show(false, false, false);
    switch (state_.load()) {
        case NodeState::NotConfigured: return show(false, false, phase);
        case NodeState::SensorFault: return show(true, false, false);
        case NodeState::Deviation: return show(true, true, false);
        // Протікання вже минуло; новий цикл за мить уточнить стан
        case NodeState::Leak:
        case NodeState::Normal: return show(false, true, false);
    }
}
