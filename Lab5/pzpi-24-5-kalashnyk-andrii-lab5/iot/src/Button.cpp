#include "Button.h"

#include <Arduino.h>

#include "config.h"

constexpr int DEBOUNCE_TICKS = 2;

void Button::begin() { pinMode(pins::BUTTON, INPUT_PULLUP); }

void Button::update(int64_t nowMs) {
    bool down = digitalRead(pins::BUTTON) == LOW;
    stableTicks_ = down == pressed_ ? 0 : stableTicks_ + 1;
    if (stableTicks_ >= DEBOUNCE_TICKS) {
        pressed_ = down;
        stableTicks_ = 0;
        if (pressed_) {
            pressedAtMs_ = nowMs;
        } else {
            ButtonAction held = pending_;
            action_ = held == ButtonAction::None ? ButtonAction::Short : held;
            pending_ = ButtonAction::None;
        }
    }
    if (!pressed_) return;
    int64_t held = nowMs - pressedAtMs_;
    if (held >= config::HOLD_FACTORY_MS) pending_ = ButtonAction::FactoryReset;
    else if (held >= config::HOLD_REBOOT_MS) pending_ = ButtonAction::Reboot;
}
