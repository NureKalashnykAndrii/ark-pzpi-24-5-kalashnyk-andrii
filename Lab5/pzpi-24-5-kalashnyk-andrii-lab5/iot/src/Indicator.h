// Світлодіод і звуковий сигнал. Працює від таймера, тому не залежить від мережі.
#pragma once

#include <atomic>

#include "Button.h"
#include "Types.h"

class Indicator {
public:
    void begin();

    // Стан без урахування протікання: воно надходить у tick() безпосередньо від датчика.
    void setState(NodeState state) { state_ = state, hasState_ = true; }
    void setLink(bool ok) { linkOk_ = ok; }
    // Вимикає звук до наступного спрацювання датчика.
    void mute() { muted_ = true; }

    void tick(int64_t nowMs, bool leak, ButtonAction hold);

private:
    static void show(bool red, bool green, bool blue);

    std::atomic<NodeState> state_{NodeState::Normal};
    std::atomic<bool> hasState_{false};
    std::atomic<bool> linkOk_{true};
    std::atomic<bool> muted_{false};
    bool wasLeak_ = false;
    bool sounding_ = false;
};
