#include "Protocol.h"

#include <ArduinoJson.h>

#include <cmath>

#include "QualityControl.h"

namespace protocol {

static double rounded(Metric metric, float value) {
    return std::round(static_cast<double>(quality::sanitize(metric, value)) * 1000.0) / 1000.0;
}

static JsonObject addReading(JsonArray readings, const char* name, double value, const std::string& time) {
    JsonObject r = readings.add<JsonObject>();
    r["metric"] = name;
    r["value"] = value;
    r["measured_at"] = time;
    return r;
}

std::string buildBatch(const MeasurementBuffer& buffer, size_t count, const char* firmwareVersion) {
    JsonDocument doc;
    doc["firmware_version"] = firmwareVersion;
    JsonArray readings = doc["readings"].to<JsonArray>();
    if (count > buffer.size()) count = buffer.size();
    for (size_t i = 0; i < count; i++) {
        const Cycle& c = buffer.at(i);
        std::string time = timefmt::iso(c.utcS);
        addReading(readings, "temperature", rounded(Metric::Temperature, c.temp), time)["raw_value"] =
            rounded(Metric::Temperature, c.tempRaw);
        addReading(readings, "ph", rounded(Metric::Ph, c.ph), time)["raw_value"] = rounded(Metric::Ph, c.phRaw);
        addReading(readings, "level", rounded(Metric::Level, c.level), time);
        addReading(readings, "leak", c.leak ? 1 : 0, time);
    }
    std::string json;
    serializeJson(doc, json);
    return json;
}

static bool readNumber(JsonVariantConst v, float& out) {
    if (!v.is<float>()) return false;
    out = v.as<float>();
    return std::isfinite(out);
}

// null означає «калібрування немає»; false — поле є, але його вміст зіпсовано.
static bool readCoefficients(JsonVariantConst v, Coefficients& out) {
    out = Coefficients();
    if (v.isNull()) return true;
    return readNumber(v["slope"], out.slope) && readNumber(v["offset"], out.offset);
}

static bool readLimits(JsonVariantConst v, Limits& out) {
    out = Limits();
    if (v.isNull()) return true;
    out.present = true;
    return readNumber(v["temp_min"], out.tempMin) && readNumber(v["temp_max"], out.tempMax) &&
           readNumber(v["ph_min"], out.phMin) && readNumber(v["ph_max"], out.phMax) &&
           readNumber(v["level_min"], out.levelMin) && readNumber(v["level_max"], out.levelMax);
}

bool parseConfig(const std::string& json, ServerConfig& config, int64_t& serverUtcS) {
    JsonDocument doc;
    if (deserializeJson(doc, json)) return false;

    ServerConfig parsed;
    parsed.intervalS = doc["interval_s"] | 0;
    if (parsed.intervalS < 1 || parsed.intervalS > 86400) return false;
    if (!readLimits(doc["limits"], parsed.limits)) return false;
    if (!readCoefficients(doc["calibrations"]["temperature"], parsed.temperature)) return false;
    if (!readCoefficients(doc["calibrations"]["ph"], parsed.ph)) return false;

    int64_t utc;
    if (!timefmt::parseIso(doc["server_time"] | "", utc)) return false;
    config = parsed;
    serverUtcS = utc;
    return true;
}

bool parseBatchResult(const std::string& json, BatchResult& result) {
    JsonDocument doc;
    if (deserializeJson(doc, json) || !doc["accepted"].is<int>()) return false;
    result.accepted = doc["accepted"];
    result.duplicates = doc["duplicates"] | 0;
    result.events = doc["events_created"] | 0;
    return true;
}

std::string parseError(const std::string& json) {
    JsonDocument doc;
    if (deserializeJson(doc, json)) return "";
    JsonVariantConst detail = doc["detail"];
    if (detail.is<const char*>()) return detail.as<const char*>();
    return detail[0]["msg"] | "";
}

}  // namespace protocol
