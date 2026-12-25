#include "Evaluator.h"

#include "QualityControl.h"

namespace evaluator {

static bool outside(Metric metric, float value, float low, float high) {
    return quality::classify(metric, value) == Quality::Valid && (value < low || value > high);
}

bool hasFault(const Cycle& c) {
    return quality::classify(Metric::Temperature, c.temp) == Quality::Invalid ||
           quality::classify(Metric::Ph, c.ph) == Quality::Invalid ||
           quality::classify(Metric::Level, c.level) == Quality::Invalid;
}

bool hasDeviation(const Cycle& c, const Limits& l) {
    if (!l.present) return false;
    return outside(Metric::Temperature, c.temp, l.tempMin, l.tempMax) ||
           outside(Metric::Ph, c.ph, l.phMin, l.phMax) ||
           outside(Metric::Level, c.level, l.levelMin, l.levelMax);
}

NodeState evaluate(const Cycle& cycle, const Limits& limits, bool configured) {
    if (cycle.leak) return NodeState::Leak;
    if (!configured) return NodeState::NotConfigured;
    if (hasFault(cycle)) return NodeState::SensorFault;
    if (hasDeviation(cycle, limits)) return NodeState::Deviation;
    return NodeState::Normal;
}

}  // namespace evaluator
