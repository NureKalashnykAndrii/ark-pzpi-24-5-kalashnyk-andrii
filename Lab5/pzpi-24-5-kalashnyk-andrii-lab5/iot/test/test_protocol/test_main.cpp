// JSON обміну із сервером.
#include <ArduinoJson.h>
#include <unity.h>

#include <cmath>
#include <cstdio>

#include "Protocol.h"

void setUp() {}
void tearDown() {}

constexpr int64_t T0 = 1798020000;  // 2026-12-23T10:00:00Z

static Cycle cycle(float temp, float ph, float level, bool leak, int64_t utcS) {
    Cycle c;
    c.tempRaw = c.temp = temp;
    c.phRaw = c.ph = ph;
    c.level = level;
    c.leak = leak;
    c.utcS = utcS;
    return c;
}

static void test_batch() {
    Cycle storage[2];
    MeasurementBuffer b(storage, 2);
    Cycle c = cycle(25.5f, 7.0f, 96, false, T0);
    c.phRaw = 7.15f;
    b.push(c);
    b.push(cycle(25.123456f, 7.1f, 95.5f, true, T0 + 60));
    std::string json = protocol::buildBatch(b, 2, "1.0.0");
    printf("PAYLOAD_NORMAL %s\n", json.c_str());

    JsonDocument doc;
    TEST_ASSERT_FALSE(deserializeJson(doc, json));
    TEST_ASSERT_EQUAL_STRING("1.0.0", doc["firmware_version"]);
    TEST_ASSERT_EQUAL(8, doc["readings"].size());
    JsonObject ph = doc["readings"][1];
    TEST_ASSERT_EQUAL_STRING("ph", ph["metric"]);
    TEST_ASSERT_EQUAL_FLOAT(7.0f, ph["value"].as<float>());
    TEST_ASSERT_EQUAL_FLOAT(7.15f, ph["raw_value"].as<float>());
    TEST_ASSERT_EQUAL_STRING("2026-12-23T10:00:00Z", ph["measured_at"]);
    TEST_ASSERT_TRUE(doc["readings"][2]["raw_value"].isNull());
    TEST_ASSERT_EQUAL(1, doc["readings"][7]["value"].as<int>());
    TEST_ASSERT_TRUE(json.find("25.123,") != std::string::npos);
    TEST_ASSERT_EQUAL(2, b.size());
}

static void test_batch_takes_only_requested_count() {
    Cycle storage[3];
    MeasurementBuffer b(storage, 3);
    for (int i = 0; i < 3; i++) b.push(cycle(20.0f + i, 7, 96, false, T0 + i));
    JsonDocument doc;
    deserializeJson(doc, protocol::buildBatch(b, 1, "1.0.0"));
    TEST_ASSERT_EQUAL(4, doc["readings"].size());
    TEST_ASSERT_EQUAL_FLOAT(20.0f, doc["readings"][0]["value"].as<float>());
}

static void test_batch_never_contains_nan() {
    Cycle storage[2];
    MeasurementBuffer b(storage, 2);
    b.push(cycle(-127, -1, -1, false, T0));
    b.push(cycle(NAN, INFINITY, -INFINITY, true, T0 + 1));
    std::string json = protocol::buildBatch(b, 2, "1.0.0");
    printf("PAYLOAD_FAULT %s\n", json.c_str());
    TEST_ASSERT_TRUE(json.find("null") == std::string::npos);
    TEST_ASSERT_TRUE(json.find("NaN") == std::string::npos);
    JsonDocument doc;
    deserializeJson(doc, json);
    TEST_ASSERT_EQUAL_FLOAT(-127, doc["readings"][4]["value"].as<float>());
    TEST_ASSERT_EQUAL_FLOAT(-1, doc["readings"][5]["raw_value"].as<float>());
    TEST_ASSERT_EQUAL_FLOAT(-1, doc["readings"][6]["value"].as<float>());
}

static const char* FULL_CONFIG =
    R"({"device_id":1,"aquarium_id":2,"interval_s":30,)"
    R"("limits":{"temp_min":24.0,"temp_max":27.0,"ph_min":6.5,"ph_max":7.5,"level_min":80.0,"level_max":100.0},)"
    R"("calibrations":{"ph":{"slope":0.990099,"offset":-0.079208,"performed_at":"2026-12-01T10:00:00Z"},"temperature":null},)"
    R"("server_time":"2026-12-23T10:00:00.654321Z"})";

static void test_full_config() {
    ServerConfig c;
    int64_t utc = 0;
    TEST_ASSERT_TRUE(protocol::parseConfig(FULL_CONFIG, c, utc));
    TEST_ASSERT_EQUAL(30, c.intervalS);
    TEST_ASSERT_TRUE(c.limits.present);
    TEST_ASSERT_EQUAL_FLOAT(27, c.limits.tempMax);
    TEST_ASSERT_EQUAL_FLOAT(0.990099f, c.ph.slope);
    TEST_ASSERT_EQUAL_FLOAT(-0.079208f, c.ph.offset);
    TEST_ASSERT_EQUAL_FLOAT(1, c.temperature.slope);
    TEST_ASSERT_EQUAL_INT64(T0, utc);

    ServerConfig same;
    protocol::parseConfig(FULL_CONFIG, same, utc);
    TEST_ASSERT_TRUE(c == same);
    same.limits.phMax = 8;
    TEST_ASSERT_FALSE(c == same);
}

static void test_config_without_limits_and_calibrations() {
    ServerConfig c;
    int64_t utc = 0;
    TEST_ASSERT_TRUE(protocol::parseConfig(
        R"({"interval_s":60,"limits":null,"calibrations":{"ph":null,"temperature":null},"server_time":"2026-12-23T10:00:00Z"})", c, utc));
    TEST_ASSERT_FALSE(c.limits.present);
    TEST_ASSERT_EQUAL_FLOAT(1, c.ph.slope);
    TEST_ASSERT_TRUE(protocol::parseConfig(
        R"({"interval_s":60,"limits":null,"calibrations":{},"server_time":"2026-12-23T10:00:00Z"})", c, utc));
}

static void test_bad_config_changes_nothing() {
    ServerConfig c;
    c.intervalS = 42;
    int64_t utc = 7;
    const char* bad[] = {
        "", "<html>", "[]", "{}",
        R"({"interval_s":60,"limits":null,"calibrations":{}})",
        R"({"interval_s":0,"limits":null,"calibrations":{},"server_time":"2026-12-23T10:00:00Z"})",
        R"({"interval_s":60,"limits":{"temp_min":1},"calibrations":{},"server_time":"2026-12-23T10:00:00Z"})",
        R"({"interval_s":60,"limits":null,"calibrations":{"ph":{"slope":"x"}},"server_time":"2026-12-23T10:00:00Z"})",
    };
    for (const char* json : bad) TEST_ASSERT_FALSE_MESSAGE(protocol::parseConfig(json, c, utc), json);
    TEST_ASSERT_EQUAL(42, c.intervalS);
    TEST_ASSERT_EQUAL_INT64(7, utc);
}

static void test_responses() {
    BatchResult r;
    TEST_ASSERT_TRUE(protocol::parseBatchResult(R"({"accepted":4,"duplicates":1,"events_created":2})", r));
    TEST_ASSERT_EQUAL(4, r.accepted);
    TEST_ASSERT_EQUAL(1, r.duplicates);
    TEST_ASSERT_EQUAL(2, r.events);
    TEST_ASSERT_FALSE(protocol::parseBatchResult("<html>", r));
    TEST_ASSERT_FALSE(protocol::parseBatchResult("{}", r));

    TEST_ASSERT_EQUAL_STRING("bad key", protocol::parseError(R"({"detail":"bad key"})").c_str());
    TEST_ASSERT_EQUAL_STRING("too long", protocol::parseError(R"({"detail":[{"loc":["body"],"msg":"too long"}]})").c_str());
    TEST_ASSERT_EQUAL_STRING("", protocol::parseError("oops").c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_batch);
    RUN_TEST(test_batch_takes_only_requested_count);
    RUN_TEST(test_batch_never_contains_nan);
    RUN_TEST(test_full_config);
    RUN_TEST(test_config_without_limits_and_calibrations);
    RUN_TEST(test_bad_config_changes_nothing);
    RUN_TEST(test_responses);
    return UNITY_END();
}
