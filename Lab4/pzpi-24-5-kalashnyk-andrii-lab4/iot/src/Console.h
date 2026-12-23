// Монітор порту: введення команд і повідомлення з часом.
#pragma once

#include <string>

#include "Clock.h"
#include "CommandParser.h"

class Console {
public:
    explicit Console(const Clock& clock) : clock_(clock) {}
    void begin();

    // true, якщо введено повний рядок.
    bool poll(Command& command);

    // Повідомлення про подію: з часом UTC або часом від увімкнення.
    void log(const char* format, ...) __attribute__((format(printf, 2, 3)));
    // Рядок відповіді на команду: без часу.
    void print(const char* format, ...) __attribute__((format(printf, 2, 3)));
    void printHelp();

private:
    void printLine(const char* prefix, const char* text);

    const Clock& clock_;
    InputFilter filter_;
    std::string line_;
    bool overflow_ = false;
};

// Число з десятковою комою.
std::string number(float value, int digits);

// «4 показання», «8 показань»
std::string readingsText(size_t count);
