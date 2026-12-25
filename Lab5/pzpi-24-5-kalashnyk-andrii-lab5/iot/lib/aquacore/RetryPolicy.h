// Коли надсилати і скільки чекати після невдачі.
#pragma once

#include <cstdint>

#include "Types.h"

enum class Outcome : uint8_t {
    Ok,
    Retry,         // немає зв'язку, таймаут, помилка сервера: дані лишаються в буфері
    Unauthorized,  // ключ відхилено: дані лишаються в буфері
    Rejected       // сервер не прийме цей пакет ніколи
};

// Код HTTP; від'ємний або 0 означає, що відповіді не було.
Outcome classifyStatus(int httpStatus);

class RetryPolicy {
public:
    void onFailure(int64_t nowMs);
    void onUnauthorized(int64_t nowMs);
    void reset();

    bool ready(int64_t nowMs) const { return nowMs >= nextAtMs_; }
    int delayS() const { return delayS_; }

private:
    static constexpr int FIRST_S = 5;
    static constexpr int MAX_S = 60;
    int delayS_ = 0;
    int64_t nextAtMs_ = 0;
};

// Економний режим надсилає раз на 2 цикли, а про проблему повідомляє одразу.
bool dueToSend(bool eco, uint32_t cyclesSinceSend, NodeState state);
