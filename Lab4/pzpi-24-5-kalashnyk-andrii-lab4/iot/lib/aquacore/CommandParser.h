// Розбір рядка, введеного в моніторі порту.
#pragma once

#include <cstdint>
#include <string>

enum class CommandType : uint8_t {
    Empty, Unknown, Invalid,
    Help, Status, Show, Raw, Wifi, Server, Key, Test, Sync, PowerNormal, PowerEco, Reboot, FactoryReset, Yes
};

struct Command {
    CommandType type = CommandType::Empty;
    std::string arg1;   // назва мережі, адреса або ключ
    std::string arg2;   // пароль мережі
    std::string error;  // пояснення для Invalid
};

Command parseCommand(const std::string& line);

// Відкидає стрілки та інші службові клавіші: термінал надсилає їх кількома символами
// (ESC [ D), які інакше потрапили б у команду.
class InputFilter {
public:
    // true, якщо символ належить тексту команди.
    bool accept(char c);

private:
    enum class State : uint8_t { Text, Escape, Sequence };
    State state_ = State::Text;
};

// Введений текст для показу на екрані: параметри, які можуть бути секретом, замінено зірочками.
std::string maskInput(const std::string& line);

// Перевіряє схему http/https і прибирає кінцеві «/».
bool normalizeServerUrl(const std::string& input, std::string& output);
