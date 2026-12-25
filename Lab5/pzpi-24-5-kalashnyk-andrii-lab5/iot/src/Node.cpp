#include "Node.h"

#include <Arduino.h>
#include <esp_timer.h>

#include <algorithm>
#include <cmath>

#include "Calibration.h"
#include "Evaluator.h"
#include "QualityControl.h"
#include "config.h"

static Cycle bufferStorage[config::BUFFER_CYCLES];

static int64_t nowMillis() { return esp_timer_get_time() / 1000; }

static const char* stateName(NodeState state) {
    switch (state) {
        case NodeState::Leak: return "ПРОТІКАННЯ";
        case NodeState::NotConfigured: return "НЕ НАЛАШТОВАНО";
        case NodeState::SensorFault: return "НЕСПРАВНІСТЬ ДАТЧИКА";
        case NodeState::Deviation: return "ВІДХИЛЕННЯ ВІД МЕЖ";
        case NodeState::Normal: return "НОРМА";
    }
    return "";
}

Node::Node() : console_(clock_), buffer_(bufferStorage, config::BUFFER_CYCLES) {}

void Node::begin() {
    console_.begin();
    console_.print("\nAquaStar, вимірювальний вузол, прошивка %s. Перелік команд: help", config::FIRMWARE_VERSION);

    store_.load(settings_, config_);
    sensors_.begin();
    button_.begin();
    indicator_.begin();
    ticker_.attach_ms(config::TICK_MS, onTick, this);

    api_.configure(settings_.serverUrl, settings_.key);
    network_.begin(settings_.ssid, settings_.password);
    setPower(settings_.eco);
    refreshIndicator();

    int64_t now = nowMillis();
    nextCycleMs_ = now;
    if (settings_.key.empty()) {
        console_.log("Ключ вузла не задано. Введіть: key <ключ>");
    } else {
        // Перший цикл трохи чекає, щоб застосувати свіжі межі й калібрування
        nextCycleMs_ = now + config::FIRST_CONFIG_WAIT_MS;
        serverChanged();
    }
}

void Node::onTick(Node* node) {
    node->sensors_.pollLeak();
    node->button_.update(nowMillis());
    node->indicator_.tick(nowMillis(), node->sensors_.leak(), node->button_.pending());
}

void Node::update() {
    Command command;
    if (console_.poll(command)) execute(command);
    updateButton();

    int64_t now = nowMillis();
    if (resetConfirmMs_ != 0 && now > resetConfirmMs_) {
        resetConfirmMs_ = 0;
        console_.log("Скидання не підтверджено, усе лишилося без змін.");
    }
    updateNetwork(now);
    updateLeak();
    updateMeasurement(now);
    updateExchange(now);

    if (rebootMs_ != 0 && (!exchangeWanted_ || nowMillis() > rebootMs_)) {
        if (buffer_.size() > 0) {
            console_.log("Не вдалося надіслати %s, вони будуть втрачені.",
                         readingsText(buffer_.size() * protocol::READINGS_PER_CYCLE).c_str());
        }
        console_.log("Перезавантаження...");
        Serial.flush();
        ESP.restart();
    }
}

// ---------- Вимірювання ----------

void Node::updateLeak() {
    bool leak = sensors_.leak();
    if (leak == knownLeak_) return;
    knownLeak_ = leak;
    if (leak) leakSeen_ = true;
    console_.log(leak ? "УВАГА: виявлено протікання!" : "Датчик протікання знову сухий.");
    cycleWanted_ = true;
    sendAtOnce_ = true;
}

void Node::updateMeasurement(int64_t nowMs) {
    if (!sensors_.busy() && rebootMs_ == 0) {
        bool due = nowMs >= nextCycleMs_;
        if (due || cycleWanted_ || rawWanted_) {
            cycleRunning_ = due || cycleWanted_;
            cycleWanted_ = false;
            cycleStartMs_ = nowMs;
            sensors_.start(nowMs);
        }
        if (due) {
            nextCycleMs_ += config_.intervalS * 1000LL;
            if (nextCycleMs_ <= nowMs) nextCycleMs_ = nowMs + config_.intervalS * 1000LL;
        }
    }
    if (sensors_.update(nowMs)) finishMeasurement();
}

void Node::finishMeasurement() {
    Cycle c;
    c.uptimeS = cycleStartMs_ / 1000;
    c.tempRaw = quality::sanitize(Metric::Temperature, sensors_.temperatureRaw());
    c.phRaw = quality::sanitize(Metric::Ph, sensors_.phRaw());
    c.temp = calibration::apply(Metric::Temperature, c.tempRaw, config_.temperature);
    c.ph = calibration::apply(Metric::Ph, c.phRaw, config_.ph);
    c.level = quality::sanitize(Metric::Level, sensors_.level());
    c.leak = sensors_.leak() || (cycleRunning_ && leakSeen_);

    if (rawWanted_) {
        rawWanted_ = false;
        printRaw(c);
    }
    if (!cycleRunning_) return;
    cycleRunning_ = false;
    // Протікання вже скінчилося: наступний цикл повідомить, що знову сухо
    if (leakSeen_ && !sensors_.leak()) cycleWanted_ = true;
    leakSeen_ = false;

    last_ = c;
    hasCycle_ = true;
    refreshIndicator();
    printMeasurement(c);

    buffer_.push(c);
    buffer_.resolveTime(clock_);
    cyclesSinceSend_++;
    NodeState state = evaluator::evaluate(c, config_.limits, configured());
    if (sendAtOnce_ || dueToSend(settings_.eco, cyclesSinceSend_, state)) requestExchange(sendAtOnce_);
    sendAtOnce_ = false;
}

// Без одиниць: «25,50» або «немає сигналу» для коду несправності.
static std::string valueText(Metric metric, float value, int digits, const char* unit) {
    if (quality::isFaultCode(metric, value)) return "немає сигналу (" + number(value, 0) + ")";
    return number(value, digits) + unit;
}

void Node::printMeasurement(const Cycle& c) {
    console_.log("Виміряно: температура %s (сире %s) | pH %s (сире %s) | рівень %s | %s",
                 valueText(Metric::Temperature, c.temp, 2, " °C").c_str(), number(c.tempRaw, 2).c_str(),
                 valueText(Metric::Ph, c.ph, 2, "").c_str(), number(c.phRaw, 2).c_str(),
                 valueText(Metric::Level, c.level, 0, " %").c_str(), c.leak ? "ПРОТІКАННЯ" : "сухо");
    console_.log("Стан: %s", stateName(evaluator::evaluate(c, config_.limits, configured())));
}

void Node::printRaw(const Cycle& c) {
    console_.print("Температура: сире %s, каліброване %s °C", number(c.tempRaw, 3).c_str(), number(c.temp, 3).c_str());
    console_.print("pH: сире %s, каліброване %s", number(c.phRaw, 3).c_str(), number(c.ph, 3).c_str());
    console_.print("Рівень: %s %%, протікання: %s", number(c.level, 1).c_str(), c.leak ? "так" : "ні");
}

void Node::refreshIndicator() {
    if (hasCycle_) {
        Cycle dry = last_;
        dry.leak = false;
        indicator_.setState(evaluator::evaluate(dry, config_.limits, configured()));
    } else if (!configured()) {
        indicator_.setState(NodeState::NotConfigured);
    }
}

// ---------- Обмін із сервером ----------

void Node::requestExchange(bool immediately) {
    if (!exchangeWanted_) configFresh_ = false;
    exchangeWanted_ = true;
    if (immediately) retry_.reset();
}

void Node::updateExchange(int64_t nowMs) {
    if (!exchangeWanted_ && !testWanted_) return;
    if (settings_.key.empty()) {
        if (testWanted_) console_.print("Спочатку задайте ключ: key <ключ>");
        exchangeWanted_ = testWanted_ = false;
        releaseNetwork();
        return;
    }
    if (!testWanted_ && !retry_.ready(nowMs)) {
        releaseNetwork();
        return;
    }
    if (!network_.connected()) {
        network_.on(nowMs);
        if (networkWaitMs_ == 0) networkWaitMs_ = nowMs;
        if (nowMs - networkWaitMs_ < config::WIFI_CONNECT_MS) return;
        networkWaitMs_ = 0;
        testWanted_ = false;
        ApiResponse noNetwork;
        noNetwork.error = "немає підключення до Wi-Fi";
        handleFailure(noNetwork);
        return;
    }
    networkWaitMs_ = 0;

    if (testWanted_) {
        testWanted_ = false;
        runTest();
        return;
    }
    // Без часу сервера показанням ще не можна обчислити UTC
    if (!clock_.synced() && !fetchConfig()) return;
    buffer_.resolveTime(clock_);
    // За один прохід - одна частина, щоб між ними працювали команди й позачергові цикли
    if (buffer_.size() > 0) {
        sendBatch();
        return;
    }
    if (configFresh_ || fetchConfig()) finishExchange();
}

void Node::sendBatch() {
    size_t cycles = std::min(buffer_.size(), config::CYCLES_PER_BATCH);
    std::string count = readingsText(cycles * protocol::READINGS_PER_CYCLE);
    ApiResponse response = api_.postMeasurements(protocol::buildBatch(buffer_, cycles, config::FIRMWARE_VERSION));

    BatchResult result;
    switch (classifyStatus(response.status)) {
        case Outcome::Ok:
            if (!protocol::parseBatchResult(response.body, result)) {
                response.error = "незрозуміла відповідь";
                handleFailure(response);
                return;
            }
            buffer_.removeConfirmed(cycles);
            console_.log("Надіслано %s: прийнято %d, дублікатів %d, нових подій %d", count.c_str(), result.accepted,
                         result.duplicates, result.events);
            break;
        case Outcome::Rejected:
            // Повтор дав би ту саму відповідь і заблокував чергу
            buffer_.discard(cycles);
            console_.log("Сервер відхилив %s, їх видалено з буфера: %s", count.c_str(),
                         protocol::parseError(response.body).c_str());
            break;
        case Outcome::Unauthorized:
        case Outcome::Retry:
            handleFailure(response);
            break;
    }
}

bool Node::fetchConfig() {
    ApiResponse response = api_.getConfig();
    ServerConfig config;
    int64_t serverUtcS = 0;
    if (response.status == 200 && protocol::parseConfig(response.body, config, serverUtcS)) {
        clock_.sync(serverUtcS, esp_timer_get_time() / 1000000);
        configFresh_ = true;
        keyRejected_ = false;
        applyConfig(config);
        return true;
    }
    if (response.status == 200) response.error = "незрозуміла відповідь";
    handleFailure(response);
    return false;
}

void Node::applyConfig(const ServerConfig& config) {
    int64_t now = nowMillis();
    if (!(config == config_)) {
        // Пам'ять має обмежений ресурс записів, тому зберігаємо лише зміни
        config_ = config;
        store_.saveConfig(config_);
        nextCycleMs_ = std::min(nextCycleMs_, now + config_.intervalS * 1000LL);
        console_.log("Отримано нову конфігурацію: інтервал %d с, межі %s, калібрування pH %s, температури %s",
                     static_cast<int>(config_.intervalS), config_.limits.present ? "задано" : "не задано",
                     config_.ph == Coefficients() ? "немає" : "є", config_.temperature == Coefficients() ? "немає" : "є");
    }
    if (!hasCycle_) nextCycleMs_ = std::min(nextCycleMs_, now);
    refreshIndicator();
}

void Node::runTest() {
    if (fetchConfig()) {
        console_.print("З'єднання справне: сервер відповів, ключ прийнято.");
        indicator_.setLink(true);
        retry_.reset();
    }
    if (!exchangeWanted_) releaseNetwork();
}

void Node::handleFailure(const ApiResponse& response) {
    int64_t now = nowMillis();
    std::string reason = response.error.empty() ? "код " + std::to_string(response.status) : response.error;
    std::string buffered = readingsText(buffer_.size() * protocol::READINGS_PER_CYCLE);
    if (classifyStatus(response.status) == Outcome::Unauthorized) {
        retry_.onUnauthorized(now);
        keyRejected_ = true;
        reason = "ключ відхилено";
        // Зв'язок є, проблема лише в ключі
        indicator_.setLink(true);
        console_.log("Сервер відхилив ключ вузла. У буфері %s, наступна спроба через %d с", buffered.c_str(),
                     retry_.delayS());
    } else {
        retry_.onFailure(now);
        indicator_.setLink(false);
        console_.log("Сервер недоступний (%s). У буфері %s, наступна спроба через %d с", reason.c_str(),
                     buffered.c_str(), retry_.delayS());
    }
    lastExchange_ = "помилка: " + reason;
    refreshIndicator();
    // Перед перезавантаженням вистачає однієї спроби
    exchangeWanted_ = rebootMs_ == 0;
    releaseNetwork();
}

void Node::finishExchange() {
    exchangeWanted_ = false;
    cyclesSinceSend_ = 0;
    retry_.reset();
    indicator_.setLink(true);
    lastExchange_ = "успішний о " + timefmt::clock(clock_.toUtc(esp_timer_get_time() / 1000000)) + " UTC";
    releaseNetwork();
}

// В економному режимі Wi-Fi працює лише під час обміну.
void Node::releaseNetwork() {
    if (settings_.eco && !network_.trialRunning()) network_.off();
}

// ---------- Мережа, кнопка, команди ----------

void Node::updateNetwork(int64_t nowMs) {
    switch (network_.update(nowMs)) {
        case TrialResult::Connected:
            settings_.ssid = newSsid_;
            settings_.password = newPassword_;
            store_.save(settings_);
            console_.log("Нову мережу «%s» збережено.", settings_.ssid.c_str());
            requestExchange(true);
            break;
        case TrialResult::Failed:
            console_.log("Не вдалося підключитися за 15 с. Повернуто попередню мережу «%s».", settings_.ssid.c_str());
            if (!exchangeWanted_) releaseNetwork();
            break;
        case TrialResult::None: break;
    }
    bool connected = network_.connected();
    if (connected != wasConnected_) {
        wasConnected_ = connected;
        if (connected) console_.log("Wi-Fi підключено, IP %s", network_.ip().c_str());
        else if (network_.enabled()) console_.log("Зв'язок із Wi-Fi втрачено.");
        else console_.log("Wi-Fi вимкнено до наступного обміну.");
    }
}

void Node::updateButton() {
    switch (button_.take()) {
        case ButtonAction::Short:
            if (sensors_.leak()) {
                indicator_.mute();
                console_.log("Звук вимкнено до наступного спрацювання.");
            }
            break;
        case ButtonAction::Reboot: startReboot(); break;
        case ButtonAction::FactoryReset: factoryReset(); break;
        case ButtonAction::None: break;
    }
}

void Node::execute(const Command& command) {
    switch (command.type) {
        case CommandType::Empty: break;
        case CommandType::Unknown: console_.print("Невідома команда. Перелік команд: help"); break;
        case CommandType::Invalid: console_.print("Помилка: %s", command.error.c_str()); break;
        case CommandType::Help: console_.printHelp(); break;
        case CommandType::Status: printStatus(); break;
        case CommandType::Show: printSettings(); break;
        case CommandType::Raw: rawWanted_ = true; break;
        case CommandType::Wifi:
            newSsid_ = command.arg1;
            newPassword_ = command.arg2;
            console_.print("Підключаюся до «%s»...", newSsid_.c_str());
            network_.tryNetwork(newSsid_, newPassword_, nowMillis());
            break;
        case CommandType::Server:
            settings_.serverUrl = command.arg1;
            store_.save(settings_);
            console_.print("Адресу сервера збережено: %s", settings_.serverUrl.c_str());
            serverChanged();
            break;
        case CommandType::Key:
            settings_.key = command.arg1;
            store_.save(settings_);
            console_.print("Ключ збережено.");
            serverChanged();
            break;
        case CommandType::Test:
            testWanted_ = true;
            console_.print("Перевіряю з'єднання із %s...", settings_.serverUrl.c_str());
            break;
        case CommandType::Sync:
            cycleWanted_ = true;
            sendAtOnce_ = true;
            break;
        case CommandType::PowerNormal:
        case CommandType::PowerEco:
            settings_.eco = command.type == CommandType::PowerEco;
            store_.save(settings_);
            setPower(settings_.eco);
            console_.print("Режим енергоспоживання: %s", settings_.eco ? "eco" : "normal");
            break;
        case CommandType::Reboot: startReboot(); break;
        case CommandType::FactoryReset:
            resetConfirmMs_ = nowMillis() + config::CONFIRM_MS;
            console_.print("Буде видалено всі налаштування. Для підтвердження введіть yes упродовж 10 с.");
            break;
        case CommandType::Yes:
            if (resetConfirmMs_ != 0) factoryReset();
            else console_.print("Немає дії, яку треба підтвердити.");
            break;
    }
}

void Node::serverChanged() {
    api_.configure(settings_.serverUrl, settings_.key);
    keyRejected_ = false;
    refreshIndicator();
    if (api_.secure() && !ApiClient::hasCertificate()) {
        console_.log("УВАГА: сертифікат сервера не перевіряється (файл ca_cert.h порожній).");
    }
    requestExchange(true);
}

void Node::setPower(bool eco) {
    setCpuFrequencyMhz(eco ? config::CPU_ECO_MHZ : config::CPU_NORMAL_MHZ);
    if (!eco) network_.on(nowMillis());
    else if (!exchangeWanted_ && !testWanted_) releaseNetwork();
}

void Node::startReboot() {
    console_.log("Надсилаю буфер перед перезавантаженням...");
    rebootMs_ = nowMillis() + config::REBOOT_LIMIT_MS;
    if (buffer_.size() > 0) requestExchange(true);
    else exchangeWanted_ = false;
}

void Node::factoryReset() {
    store_.factoryReset();
    console_.log("Відновлено заводські значення. Перезавантаження...");
    Serial.flush();
    ESP.restart();
}

void Node::printStatus() {
    int64_t uptimeS = esp_timer_get_time() / 1000000;
    const char* network = network_.connected() ? "підключено" : network_.enabled() ? "підключення..." : "вимкнено";
    console_.print("Мережа: %s, %s, IP %s", settings_.ssid.c_str(), network,
                   network_.connected() ? network_.ip().c_str() : "немає");
    console_.print("Сервер: %s", settings_.serverUrl.c_str());
    console_.print("Останній обмін: %s", lastExchange_.c_str());
    console_.print("Час: %s", clock_.synced() ? timefmt::iso(clock_.toUtc(uptimeS)).c_str() : "ще не отримано від сервера");
    console_.print("Стан: %s", hasCycle_ ? stateName(evaluator::evaluate(last_, config_.limits, configured()))
                                         : "ще не виміряно");
    console_.print("Буфер: %u із %u циклів, втрачено %u", static_cast<unsigned>(buffer_.size()),
                   static_cast<unsigned>(buffer_.capacity()), static_cast<unsigned>(buffer_.lost()));
    console_.print("Режим: %s, інтервал %d с", settings_.eco ? "eco" : "normal", static_cast<int>(config_.intervalS));
    console_.print("Працює: %lld хв, вільна пам'ять %u байтів (найменше було %u)",
                   static_cast<long long>(uptimeS / 60), static_cast<unsigned>(ESP.getFreeHeap()),
                   static_cast<unsigned>(ESP.getMinFreeHeap()));
}

void Node::printSettings() {
    std::string key = "не задано";
    if (!settings_.key.empty()) {
        // Короткий ключ не показуємо навіть частково
        key = settings_.key.size() > 8 ? "****" + settings_.key.substr(settings_.key.size() - 4) : "****";
    }
    console_.print("Wi-Fi: %s, пароль: %s", settings_.ssid.c_str(), settings_.password.empty() ? "немає" : "********");
    console_.print("Сервер: %s", settings_.serverUrl.c_str());
    console_.print("Ключ: %s", key.c_str());
    console_.print("Режим: %s, інтервал %d с", settings_.eco ? "eco" : "normal", static_cast<int>(config_.intervalS));
    const Limits& l = config_.limits;
    if (l.present) {
        console_.print("Межі: температура %s–%s °C, pH %s–%s, рівень %s–%s %%", number(l.tempMin, 1).c_str(),
                       number(l.tempMax, 1).c_str(), number(l.phMin, 2).c_str(), number(l.phMax, 2).c_str(),
                       number(l.levelMin, 0).c_str(), number(l.levelMax, 0).c_str());
    } else {
        console_.print("Межі: не задано");
    }
    printCalibration("температури", config_.temperature);
    printCalibration("pH", config_.ph);
}

void Node::printCalibration(const char* name, const Coefficients& c) {
    console_.print("Калібрування %s: %s * сире %s %s", name, number(c.slope, 4).c_str(), c.offset < 0 ? "-" : "+",
                   number(std::fabs(c.offset), 4).c_str());
}
