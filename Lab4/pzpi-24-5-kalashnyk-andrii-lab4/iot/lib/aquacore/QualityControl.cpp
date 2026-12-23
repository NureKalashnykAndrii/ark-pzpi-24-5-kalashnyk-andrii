#include "QualityControl.h"

#include <cmath>

namespace quality {

float faultCode(Metric metric) {
    return metric == Metric::Temperature ? TEMP_FAULT_CODE : FAULT_CODE;
}

bool isFaultCode(Metric metric, float value) {
    return metric != Metric::Leak && value == faultCode(metric);
}

Quality classify(Metric metric, float value) {
    float low = 0, high = 1;
    switch (metric) {
        case Metric::Temperature: high = 50; break;
        case Metric::Ph: high = 14; break;
        case Metric::Level: high = 100; break;
        case Metric::Leak: break;
    }
    // Порівняння з NaN хибне, тому NaN теж недостовірний
    return value >= low && value <= high ? Quality::Valid : Quality::Invalid;
}

float sanitize(Metric metric, float value) {
    constexpr float SERVER_MAX = 99999;
    return std::isfinite(value) && std::fabs(value) <= SERVER_MAX ? value : faultCode(metric);
}

}  // namespace quality
