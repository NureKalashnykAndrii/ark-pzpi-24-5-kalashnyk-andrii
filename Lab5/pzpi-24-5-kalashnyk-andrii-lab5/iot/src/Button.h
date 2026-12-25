// Кнопка: коротке натискання і два довгі утримання.
#pragma once

#include <atomic>
#include <cstdint>

enum class ButtonAction : uint8_t { None, Short, Reboot, FactoryReset };

class Button {
public:
    void begin();
    // Викликається таймером.
    void update(int64_t nowMs);

    // Дія після відпускання; повертається один раз.
    ButtonAction take() { return action_.exchange(ButtonAction::None); }
    // Що станеться, якщо відпустити кнопку зараз (для підказки кольором).
    ButtonAction pending() const { return pending_; }

private:
    bool pressed_ = false;
    int stableTicks_ = 0;
    int64_t pressedAtMs_ = 0;
    std::atomic<ButtonAction> action_{ButtonAction::None};
    std::atomic<ButtonAction> pending_{ButtonAction::None};
};
