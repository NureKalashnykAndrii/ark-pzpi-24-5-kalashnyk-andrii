// Первинний контроль якості: ті самі фізичні межі, що й на сервері.
#pragma once

#include "Types.h"

namespace quality {

constexpr float TEMP_FAULT_CODE = -127;  // так DS18B20 позначає обрив
constexpr float FAULT_CODE = -1;         // pH і рівень

float faultCode(Metric metric);
bool isFaultCode(Metric metric, float value);
Quality classify(Metric metric, float value);

// NaN, нескінченність і завеликі числа замінює кодом несправності:
// через одне таке число сервер відхилив би весь пакет.
float sanitize(Metric metric, float value);

}  // namespace quality
