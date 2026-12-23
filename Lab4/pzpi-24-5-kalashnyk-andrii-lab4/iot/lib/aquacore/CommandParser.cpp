#include "CommandParser.h"

#include <vector>

static bool isSpace(char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }

static std::string trim(const std::string& s) {
    size_t from = 0, to = s.size();
    while (from < to && isSpace(s[from])) from++;
    while (to > from && isSpace(s[to - 1])) to--;
    return s.substr(from, to - from);
}

static std::string lower(std::string s) {
    for (char& c : s) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    return s;
}

// Ділить текст на слова; у лапках пробіли зберігаються. false — лапки не закрито.
static bool splitWords(const std::string& s, std::vector<std::string>& words) {
    size_t i = 0;
    while (i < s.size()) {
        if (isSpace(s[i])) {
            i++;
            continue;
        }
        size_t end;
        if (s[i] == '"') {
            end = s.find('"', ++i);
            if (end == std::string::npos) return false;
            words.push_back(s.substr(i, end - i));
            i = end + 1;
        } else {
            end = i;
            while (end < s.size() && !isSpace(s[end])) end++;
            words.push_back(s.substr(i, end - i));
            i = end;
        }
    }
    return true;
}

bool normalizeServerUrl(const std::string& input, std::string& output) {
    std::string url = trim(input);
    std::string scheme;
    if (lower(url.substr(0, 7)) == "http://") scheme = "http://";
    else if (lower(url.substr(0, 8)) == "https://") scheme = "https://";
    else return false;

    std::string rest = url.substr(scheme.size());
    while (!rest.empty() && rest.back() == '/') rest.pop_back();
    if (rest.empty() || rest[0] == '/' || rest[0] == ':') return false;
    for (char c : rest) {
        if (isSpace(c) || c == '"') return false;
    }
    output = scheme + rest;
    return true;
}

bool InputFilter::accept(char c) {
    unsigned char byte = static_cast<unsigned char>(c);
    if (byte == 0x1B) {
        state_ = State::Escape;
        return false;
    }
    if (byte < 0x20) {
        state_ = State::Text;
        return false;
    }
    if (state_ == State::Escape) {
        state_ = c == '[' || c == 'O' ? State::Sequence : State::Text;
        return false;
    }
    if (state_ == State::Sequence) {
        // Послідовність завершує літера або «~»
        if (byte >= 0x40 && byte <= 0x7E) state_ = State::Text;
        return false;
    }
    return true;
}

std::string maskInput(const std::string& line) {
    constexpr size_t LONGEST_NAME = 13;  // factory-reset; довше слово може бути ключем, уведеним без команди
    size_t start = 0;
    while (start < line.size() && isSpace(line[start])) start++;
    size_t end = start;
    while (end < line.size() && !isSpace(line[end])) end++;

    // Приховуємо й параметри невідомих команд: у слові key могла бути помилка
    std::string name = lower(line.substr(start, end - start));
    if (name == "server" || name == "power") return line;

    std::string shown;
    for (size_t i = 0; i < line.size(); i++) {
        bool hidden = i >= end || i - start >= LONGEST_NAME;
        if (i < start || !hidden || isSpace(line[i])) shown += line[i];
        else if ((line[i] & 0xC0) != 0x80) shown += '*';  // одна зірочка на літеру, а не на байт
    }
    return shown;
}

static Command invalid(const char* error) {
    Command c;
    c.type = CommandType::Invalid;
    c.error = error;
    return c;
}

static Command parseWifi(const std::string& rest) {
    std::vector<std::string> words;
    if (!splitWords(rest, words)) return invalid("не закрито лапки");
    if (words.empty() || words.size() > 2 || words[0].empty()) {
        return invalid("потрібно: wifi \"назва\" \"пароль\"");
    }
    if (words[0].size() > 32) return invalid("назва мережі довша за 32 байти");
    Command c;
    c.type = CommandType::Wifi;
    c.arg1 = words[0];
    if (words.size() == 2) c.arg2 = words[1];
    if (!c.arg2.empty() && (c.arg2.size() < 8 || c.arg2.size() > 63)) {
        return invalid("пароль має містити від 8 до 63 символів");
    }
    return c;
}

Command parseCommand(const std::string& line) {
    std::string text = trim(line);
    Command c;
    if (text.empty()) return c;

    size_t end = 0;
    while (end < text.size() && !isSpace(text[end])) end++;
    std::string name = lower(text.substr(0, end));
    std::string rest = trim(text.substr(end));

    if (name == "wifi") return parseWifi(rest);
    if (name == "server") {
        if (!normalizeServerUrl(rest, c.arg1)) return invalid("адреса має починатися з http:// або https://");
        c.type = CommandType::Server;
        return c;
    }
    if (name == "key") {
        // Увесь залишок рядка — ключ: він може починатися з дефіса
        if (rest.empty()) return invalid("потрібно: key <ключ>");
        for (char ch : rest) {
            if (ch <= ' ' || ch > '~') return invalid("у ключі є недопустимі символи");
        }
        c.type = CommandType::Key;
        c.arg1 = rest;
        return c;
    }
    if (name == "power") {
        std::string mode = lower(rest);
        if (mode == "normal") c.type = CommandType::PowerNormal;
        else if (mode == "eco") c.type = CommandType::PowerEco;
        else return invalid("потрібно: power normal або power eco");
        return c;
    }

    static const struct { const char* name; CommandType type; } SIMPLE[] = {
        {"help", CommandType::Help},     {"status", CommandType::Status}, {"show", CommandType::Show},
        {"raw", CommandType::Raw},       {"test", CommandType::Test},     {"sync", CommandType::Sync},
        {"reboot", CommandType::Reboot}, {"yes", CommandType::Yes},       {"factory-reset", CommandType::FactoryReset},
    };
    c.type = CommandType::Unknown;
    for (const auto& s : SIMPLE) {
        if (name == s.name) {
            if (!rest.empty()) return invalid("ця команда не має параметрів");
            c.type = s.type;
        }
    }
    return c;
}
