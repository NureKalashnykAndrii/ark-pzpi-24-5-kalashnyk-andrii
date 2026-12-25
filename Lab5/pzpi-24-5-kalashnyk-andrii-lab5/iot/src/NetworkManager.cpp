#include "NetworkManager.h"

#include <WiFi.h>

#include "config.h"

void NetworkManager::begin(const std::string& ssid, const std::string& password) {
    ssid_ = ssid;
    password_ = password;
    WiFi.persistent(false);  // параметри мережі зберігає SettingsStore
    WiFi.setAutoReconnect(false);
}

void NetworkManager::on(int64_t nowMs) {
    if (enabled_) return;
    enabled_ = true;
    WiFi.mode(WIFI_STA);
    connect(nowMs);
}

void NetworkManager::off() {
    if (!enabled_) return;
    enabled_ = false;
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
}

bool NetworkManager::connected() const { return enabled_ && WiFi.status() == WL_CONNECTED; }

std::string NetworkManager::ip() const { return WiFi.localIP().toString().c_str(); }

void NetworkManager::connect(int64_t nowMs) {
    attemptAtMs_ = nowMs;
    int channel = ssid_ == config::DEFAULT_WIFI_SSID ? config::WOKWI_CHANNEL : 0;
    WiFi.begin(ssid_.c_str(), password_.empty() ? nullptr : password_.c_str(), channel);
}

void NetworkManager::tryNetwork(const std::string& ssid, const std::string& password, int64_t nowMs) {
    if (!trial_) {
        previousSsid_ = ssid_;
        previousPassword_ = password_;
    }
    trial_ = true;
    ssid_ = ssid;
    password_ = password;
    if (enabled_) {
        WiFi.disconnect();
        connect(nowMs);
    } else {
        on(nowMs);
    }
}

TrialResult NetworkManager::update(int64_t nowMs) {
    if (!enabled_) return TrialResult::None;
    // Одразу після зміни мережі стан ще може належати попередній
    if (connected() && (!trial_ || WiFi.SSID() == ssid_.c_str())) {
        if (!trial_) return TrialResult::None;
        trial_ = false;
        return TrialResult::Connected;
    }
    if (nowMs - attemptAtMs_ < config::WIFI_CONNECT_MS) return TrialResult::None;

    WiFi.disconnect();
    TrialResult result = TrialResult::None;
    if (trial_) {
        trial_ = false;
        ssid_ = previousSsid_;
        password_ = previousPassword_;
        result = TrialResult::Failed;
    }
    connect(nowMs);
    return result;
}
