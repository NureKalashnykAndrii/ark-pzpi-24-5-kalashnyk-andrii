// Виводи плати, сталі й заводські значення.
#pragma once

#include <cstddef>
#include <cstdint>

namespace pins {
constexpr uint8_t TEMPERATURE = 4;
constexpr uint8_t PH = 34;  // лише ADC1: ADC2 не працює разом із Wi-Fi
constexpr uint8_t LEVEL_TRIG = 23;
constexpr uint8_t LEVEL_ECHO = 18;
constexpr uint8_t LEAK = 27;
constexpr uint8_t LED_RED = 25;
constexpr uint8_t LED_GREEN = 26;
constexpr uint8_t LED_BLUE = 33;
constexpr uint8_t BUZZER = 19;
constexpr uint8_t BUTTON = 14;
}  // namespace pins

namespace config {
constexpr char FIRMWARE_VERSION[] = "1.0.0";

constexpr char DEFAULT_WIFI_SSID[] = "Wokwi-GUEST";
constexpr int WOKWI_CHANNEL = 6;  // відомий канал позбавляє пошуку мережі
constexpr char DEFAULT_SERVER_URL[] = "http://host.wokwi.internal:8000";

constexpr size_t BUFFER_CYCLES = 720;  // 12 годин за інтервалу 60 с
constexpr size_t CYCLES_PER_BATCH = 25;

constexpr int SENSOR_ATTEMPTS = 3;
constexpr int LEAK_SAMPLES = 3;
constexpr uint32_t TICK_MS = 20;  // опитування протікання й кнопки, індикація

constexpr int64_t WIFI_CONNECT_MS = 15000;
constexpr int32_t HTTP_CONNECT_MS = 3000;
constexpr uint16_t HTTP_RESPONSE_MS = 5000;
constexpr int64_t FIRST_CONFIG_WAIT_MS = 10000;
constexpr int64_t CONFIRM_MS = 10000;
constexpr int64_t REBOOT_LIMIT_MS = 20000;

constexpr int64_t HOLD_REBOOT_MS = 3000;
constexpr int64_t HOLD_FACTORY_MS = 10000;

constexpr uint32_t CPU_NORMAL_MHZ = 240;
constexpr uint32_t CPU_ECO_MHZ = 80;
}  // namespace config
