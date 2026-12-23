// Стан вузла за показаннями, межами профілю і наявністю дійсного ключа.
#pragma once

#include "Types.h"

namespace evaluator {

bool hasFault(const Cycle& cycle);

// Недостовірні значення з межами не порівнюються.
bool hasDeviation(const Cycle& cycle, const Limits& limits);

NodeState evaluate(const Cycle& cycle, const Limits& limits, bool configured);

}  // namespace evaluator
