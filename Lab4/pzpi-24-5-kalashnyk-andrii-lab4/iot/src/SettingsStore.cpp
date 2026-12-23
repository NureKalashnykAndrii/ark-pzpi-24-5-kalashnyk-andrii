#include "SettingsStore.h"

#include <Preferences.h>

#include "config.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

static const char* NAMESPACE = "aquastar";
static const char* INITIALIZED = "init";  // пам'ять уже використовувалася

static std::string readString(Preferences& prefs, const char* name, const char* fallback) {
    // Без перевірки бібліотека виводить у монітор порту помилку про відсутній запис
    if (!prefs.isKey(name)) return fallback;
    return prefs.getString(name, fallback).c_str();
}

void SettingsStore::load(Settings& settings, ServerConfig& config) {
    Preferences prefs;
    prefs.begin(NAMESPACE, false);
    bool firstRun = !prefs.getBool(INITIALIZED, false);
    settings.ssid = readString(prefs, "ssid", config::DEFAULT_WIFI_SSID);
    settings.password = readString(prefs, "password", "");
    settings.serverUrl = readString(prefs, "server", config::DEFAULT_SERVER_URL);
    settings.key = readString(prefs, "key", "");
    settings.eco = prefs.getBool("eco", false);

    ServerConfig stored;
    if (prefs.isKey("config") && prefs.getBytesLength("config") == sizeof(stored) &&
        prefs.getBytes("config", &stored, sizeof(stored)) == sizeof(stored)) {
        config = stored;
    }
    prefs.end();

    if (firstRun) {
        settings.key = DEV_DEVICE_KEY;
        if (DEV_SERVER_URL[0] != '\0') settings.serverUrl = DEV_SERVER_URL;
        save(settings);
    }
}

void SettingsStore::save(const Settings& settings) {
    Preferences prefs;
    prefs.begin(NAMESPACE, false);
    prefs.putString("ssid", settings.ssid.c_str());
    prefs.putString("password", settings.password.c_str());
    prefs.putString("server", settings.serverUrl.c_str());
    prefs.putString("key", settings.key.c_str());
    prefs.putBool("eco", settings.eco);
    prefs.putBool(INITIALIZED, true);
    prefs.end();
}

void SettingsStore::saveConfig(const ServerConfig& config) {
    Preferences prefs;
    prefs.begin(NAMESPACE, false);
    prefs.putBytes("config", &config, sizeof(config));
    prefs.end();
}

void SettingsStore::factoryReset() {
    Preferences prefs;
    prefs.begin(NAMESPACE, false);
    prefs.clear();
    prefs.putBool(INITIALIZED, true);
    prefs.end();
}
