// Налаштування вузла й остання конфігурація сервера в енергонезалежній пам'яті.
#pragma once

#include <string>

#include "Protocol.h"

struct Settings {
    std::string ssid;
    std::string password;
    std::string serverUrl;
    std::string key;
    bool eco = false;
};

class SettingsStore {
public:
    // За першого запуску бере значення із secrets.h.
    void load(Settings& settings, ServerConfig& config);
    void save(const Settings& settings);
    void saveConfig(const ServerConfig& config);
    // Після скидання secrets.h більше не застосовується.
    void factoryReset();
};
