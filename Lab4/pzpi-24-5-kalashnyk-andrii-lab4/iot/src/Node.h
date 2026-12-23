// Робочий цикл вузла: вимірювання, стан, буфер, обмін із сервером, команди.
#pragma once

#include <Ticker.h>

#include "ApiClient.h"
#include "Button.h"
#include "Clock.h"
#include "Console.h"
#include "Indicator.h"
#include "MeasurementBuffer.h"
#include "NetworkManager.h"
#include "RetryPolicy.h"
#include "Sensors.h"
#include "SettingsStore.h"

class Node {
public:
    Node();
    void begin();
    void update();

private:
    // Системний таймер: протікання, кнопка й індикація не чекають на мережу
    static void onTick(Node* node);

    void updateLeak();
    void updateMeasurement(int64_t nowMs);
    void finishMeasurement();
    void printMeasurement(const Cycle& cycle);
    void printRaw(const Cycle& cycle);

    void requestExchange(bool immediately);
    void updateExchange(int64_t nowMs);
    void sendBatch();
    bool fetchConfig();
    void applyConfig(const ServerConfig& config);
    void runTest();
    void handleFailure(const ApiResponse& response);
    void finishExchange();
    void releaseNetwork();

    void updateNetwork(int64_t nowMs);
    void updateButton();
    void execute(const Command& command);
    void printStatus();
    void printSettings();
    void printCalibration(const char* name, const Coefficients& c);
    void serverChanged();
    void setPower(bool eco);
    void startReboot();
    void factoryReset();

    bool configured() const { return !settings_.key.empty() && !keyRejected_; }
    void refreshIndicator();

    Clock clock_;
    Console console_;
    Sensors sensors_;
    Indicator indicator_;
    Button button_;
    SettingsStore store_;
    NetworkManager network_;
    ApiClient api_;
    MeasurementBuffer buffer_;
    RetryPolicy retry_;
    Ticker ticker_;

    Settings settings_;
    ServerConfig config_;
    Cycle last_;

    bool hasCycle_ = false;
    bool cycleRunning_ = false;   // поточне вимірювання потрапить у буфер
    bool cycleWanted_ = false;    // позачерговий цикл
    bool sendAtOnce_ = false;
    bool rawWanted_ = false;
    bool knownLeak_ = false;
    bool leakSeen_ = false;       // протікання між циклами не має загубитися
    int64_t nextCycleMs_ = 0;
    int64_t cycleStartMs_ = 0;

    bool exchangeWanted_ = false;
    bool configFresh_ = false;
    bool testWanted_ = false;
    bool keyRejected_ = false;
    int64_t networkWaitMs_ = 0;   // відколи обмін чекає на Wi-Fi; 0 — не чекає
    uint32_t cyclesSinceSend_ = 0;
    std::string lastExchange_ = "ще не було";

    bool wasConnected_ = false;
    std::string newSsid_, newPassword_;  // зберігаються лише після вдалого підключення
    int64_t resetConfirmMs_ = 0;  // до якого часу чекаємо на yes
    int64_t rebootMs_ = 0;        // крайній час перезавантаження; 0 — не заплановано
};
