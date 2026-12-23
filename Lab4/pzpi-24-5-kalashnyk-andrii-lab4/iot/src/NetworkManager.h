// Підключення до Wi-Fi: відновлення зв'язку, вимкнення, перевірка нових параметрів.
#pragma once

#include <string>

enum class TrialResult : uint8_t { None, Connected, Failed };

class NetworkManager {
public:
    void begin(const std::string& ssid, const std::string& password);
    void on(int64_t nowMs);
    void off();
    bool enabled() const { return enabled_; }
    bool connected() const;
    std::string ip() const;

    // Пробує нову мережу; якщо не вийшло — повертає попередню.
    void tryNetwork(const std::string& ssid, const std::string& password, int64_t nowMs);
    bool trialRunning() const { return trial_; }

    // Перепідключається після втрати зв'язку; повертає підсумок спроби один раз.
    TrialResult update(int64_t nowMs);

private:
    void connect(int64_t nowMs);

    std::string ssid_, password_;
    std::string previousSsid_, previousPassword_;
    bool enabled_ = false;
    bool trial_ = false;
    int64_t attemptAtMs_ = 0;
};
