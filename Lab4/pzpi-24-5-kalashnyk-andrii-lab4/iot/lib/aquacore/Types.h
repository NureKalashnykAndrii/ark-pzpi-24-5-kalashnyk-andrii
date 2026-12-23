// Спільні типи логіки вузла.
#pragma once

#include <cstdint>

enum class Metric : uint8_t { Temperature, Ph, Level, Leak };

enum class Quality : uint8_t { Valid, Invalid };

// Порядок відповідає пріоритету: менше значення важливіше.
enum class NodeState : uint8_t { Leak, NotConfigured, SensorFault, Deviation, Normal };

// Межі профілю акваріума; present = false, якщо профіль не призначено.
struct Limits {
    bool present = false;
    float tempMin = 0, tempMax = 0;
    float phMin = 0, phMax = 0;
    float levelMin = 0, levelMax = 0;
};

inline bool operator==(const Limits& a, const Limits& b) {
    if (a.present != b.present) return false;
    return !a.present || (a.tempMin == b.tempMin && a.tempMax == b.tempMax && a.phMin == b.phMin &&
                          a.phMax == b.phMax && a.levelMin == b.levelMin && a.levelMax == b.levelMax);
}

// Калібрування: значення = slope * сире + offset. Без калібрування значення не змінюється.
struct Coefficients {
    float slope = 1;
    float offset = 0;
};

inline bool operator==(const Coefficients& a, const Coefficients& b) {
    return a.slope == b.slope && a.offset == b.offset;
}

// Показання одного циклу вимірювань.
struct Cycle {
    float tempRaw = 0, temp = 0;
    float phRaw = 0, ph = 0;
    float level = 0;
    bool leak = false;
    int64_t uptimeS = 0;  // час від увімкнення, с
    int64_t utcS = 0;     // час UTC, с; 0 — ще не обчислено
};
