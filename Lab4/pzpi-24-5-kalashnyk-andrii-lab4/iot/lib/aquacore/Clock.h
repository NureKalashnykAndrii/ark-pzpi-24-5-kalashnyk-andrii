// Час вузла: час сервера плюс час від увімкнення. Поточний час передається параметром.
#pragma once

#include <cstdint>
#include <string>

class Clock {
public:
    void sync(int64_t serverUtcS, int64_t uptimeS);
    bool synced() const { return synced_; }
    int64_t toUtc(int64_t uptimeS) const { return offsetS_ + uptimeS; }

    // Час для показання. Кожен виклик повертає більше значення, ніж попередній:
    // показання з однаковим часом сервер вважає дублікатами.
    int64_t stamp(int64_t uptimeS);

private:
    bool synced_ = false;
    int64_t offsetS_ = 0;
    int64_t lastStampS_ = 0;
};

namespace timefmt {

// "2026-12-22T10:00:00Z"
std::string iso(int64_t utcS);

// "10:00:00"
std::string clock(int64_t seconds);

// Приймає дробові секунди і пояс у вигляді Z або +02:00.
bool parseIso(const std::string& text, int64_t& utcS);

}  // namespace timefmt
