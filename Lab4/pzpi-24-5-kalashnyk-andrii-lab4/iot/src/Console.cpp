#include "Console.h"

#include <Arduino.h>
#include <esp_timer.h>

constexpr size_t MAX_LINE = 256;

void Console::begin() { Serial.begin(115200); }

bool Console::poll(Command& command) {
    while (Serial.available() > 0) {
        char c = static_cast<char>(Serial.read());
        if (c == '\n' || c == '\r') {
            std::string line;
            line.swap(line_);
            filter_ = InputFilter();
            if (!line.empty()) Serial.println();
            if (overflow_) {
                overflow_ = false;
                print("Рядок задовгий, команду не виконано.");
                continue;
            }
            command = parseCommand(line);
            if (command.type != CommandType::Empty) return true;
        } else if (c == '\b' || c == 0x7F) {
            // Літера кирилиці займає два байти: разом із другим видаляємо й перший
            while (!line_.empty() && (line_.back() & 0xC0) == 0x80) line_.pop_back();
            if (!line_.empty()) {
                line_.pop_back();
                Serial.print("\b \b");
            }
        } else if (!filter_.accept(c)) {
            continue;
        } else if (line_.size() < MAX_LINE) {
            size_t shown = maskInput(line_).size();
            line_ += c;
            Serial.print(maskInput(line_).substr(shown).c_str());
        } else {
            overflow_ = true;
        }
    }
    return false;
}

void Console::log(const char* format, ...) {
    char text[512];
    va_list args;
    va_start(args, format);
    vsnprintf(text, sizeof(text), format, args);
    va_end(args);
    int64_t uptimeS = esp_timer_get_time() / 1000000;
    std::string time = clock_.synced() ? timefmt::clock(clock_.toUtc(uptimeS)) : "+" + timefmt::clock(uptimeS);
    printLine(("[" + time + "] ").c_str(), text);
}

// Повідомлення посеред набору команди не має зіпсувати введений рядок.
void Console::printLine(const char* prefix, const char* text) {
    if (!line_.empty()) Serial.println();
    Serial.print(prefix);
    Serial.println(text);
    if (!line_.empty()) Serial.print(maskInput(line_).c_str());
}

void Console::print(const char* format, ...) {
    char text[512];
    va_list args;
    va_start(args, format);
    vsnprintf(text, sizeof(text), format, args);
    va_end(args);
    printLine("", text);
}

void Console::printHelp() {
    print("Команди:");
    print("  status                    стан вузла, мережі та буфера");
    print("  show                      усі налаштування");
    print("  raw                       сирі й калібровані значення датчиків зараз");
    print("  wifi \"назва\" \"пароль\"     параметри мережі (без пароля — відкрита мережа)");
    print("  server <адреса>           адреса сервера, http:// або https://");
    print("  key <ключ>                ключ вузла");
    print("  test                      перевірити з'єднання із сервером");
    print("  sync                      виміряти й надіслати зараз");
    print("  power normal | power eco  режим енергоспоживання");
    print("  reboot                    надіслати буфер і перезавантажитися");
    print("  factory-reset             скинути все до заводських значень");
}

std::string number(float value, int digits) {
    char text[32];
    snprintf(text, sizeof(text), "%.*f", digits, static_cast<double>(value));
    for (char* c = text; *c; c++) {
        if (*c == '.') *c = ',';
    }
    return text;
}

std::string readingsText(size_t count) {
    size_t tens = count % 100, ones = count % 10;
    bool few = ones >= 1 && ones <= 4 && (tens < 11 || tens > 14);
    return std::to_string(count) + (few ? " показання" : " показань");
}
