#include "Calibration.h"

#include <cmath>

#include "QualityControl.h"

namespace calibration {

float apply(Metric metric, float raw, const Coefficients& c) {
    if (quality::isFaultCode(metric, raw)) return raw;
    return quality::sanitize(metric, c.slope * raw + c.offset);
}

float phRawFromVoltage(float volts) {
    // Напруга на краю шкали означає обрив або замикання, а не справжній pH
    if (!std::isfinite(volts) || volts < 0.03f || volts > 3.27f) return quality::FAULT_CODE;
    return volts / 3.3f * 14.0f;
}

float levelFromDistance(float cm) {
    if (!std::isfinite(cm) || cm <= 0 || cm > LEVEL_NO_ECHO_CM) return quality::FAULT_CODE;
    float level = (LEVEL_EMPTY_CM - cm) / (LEVEL_EMPTY_CM - LEVEL_FULL_CM) * 100.0f;
    if (level > LEVEL_OVERFLOW_PCT) return quality::FAULT_CODE;
    return std::fmin(std::fmax(level, 0.0f), 100.0f);
}

}  // namespace calibration
