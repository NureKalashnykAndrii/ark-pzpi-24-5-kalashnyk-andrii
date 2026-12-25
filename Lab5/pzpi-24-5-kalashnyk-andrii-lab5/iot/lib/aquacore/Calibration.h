// Перетворення сигналів датчиків на фізичні величини і калібрування.
#pragma once

#include "Types.h"

namespace calibration {

constexpr float LEVEL_EMPTY_CM = 50;  // відстань до води, коли акваріум порожній
constexpr float LEVEL_FULL_CM = 10;   // і коли повний
constexpr float LEVEL_NO_ECHO_CM = 55;
constexpr float LEVEL_OVERFLOW_PCT = 110;  // більше - датчик залито або він несправний

// Коди несправності повертаються без змін: інакше сервер не розпізнав би обрив.
float apply(Metric metric, float raw, const Coefficients& c);

float phRawFromVoltage(float volts);

float levelFromDistance(float cm);

}  // namespace calibration
