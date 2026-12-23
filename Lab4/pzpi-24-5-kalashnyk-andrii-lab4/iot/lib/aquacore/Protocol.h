// Повідомлення обміну із сервером у форматі JSON.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

#include "MeasurementBuffer.h"
#include "Types.h"

// Конфігурація вузла, яку надає сервер; зберігається в енергонезалежній пам'яті.
struct ServerConfig {
    int32_t intervalS = 60;
    Limits limits;
    Coefficients temperature;
    Coefficients ph;
};

inline bool operator==(const ServerConfig& a, const ServerConfig& b) {
    return a.intervalS == b.intervalS && a.limits == b.limits && a.temperature == b.temperature && a.ph == b.ph;
}

struct BatchResult {
    int accepted = 0;
    int duplicates = 0;
    int events = 0;
};

namespace protocol {

constexpr size_t READINGS_PER_CYCLE = 4;

// Пакет із count найстаріших циклів буфера. Час цих циклів має бути вже обчислений.
std::string buildBatch(const MeasurementBuffer& buffer, size_t count, const char* firmwareVersion);

bool parseConfig(const std::string& json, ServerConfig& config, int64_t& serverUtcS);

bool parseBatchResult(const std::string& json, BatchResult& result);

// Перше повідомлення з відповіді-помилки; порожній рядок, якщо його немає.
std::string parseError(const std::string& json);

}  // namespace protocol
