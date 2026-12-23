// Калібрування, контроль якості, стан вузла.
#include <unity.h>

#include <cmath>
#include <limits>

#include "Calibration.h"
#include "Evaluator.h"
#include "QualityControl.h"

void setUp() {}
void tearDown() {}

static Limits profile() {
    Limits l;
    l.present = true;
    l.tempMin = 24, l.tempMax = 27;
    l.phMin = 6.5f, l.phMax = 7.5f;
    l.levelMin = 80, l.levelMax = 100;
    return l;
}

static Cycle normalCycle() {
    Cycle c;
    c.tempRaw = c.temp = 25.5f;
    c.phRaw = c.ph = 7.1f;
    c.level = 96;
    return c;
}

// Коефіцієнти обчислюються так само, як на сервері.
static void test_one_point_calibration() {
    Coefficients c{1.0f, 7.00f - 7.15f};
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 7.00f, calibration::apply(Metric::Ph, 7.15f, c));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 3.97f, calibration::apply(Metric::Ph, 4.12f, c));
}

static void test_two_point_calibration() {
    Coefficients c;
    c.slope = (7.00f - 4.00f) / (7.15f - 4.12f);
    c.offset = 7.00f - c.slope * 7.15f;
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 7.00f, calibration::apply(Metric::Ph, 7.15f, c));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 4.00f, calibration::apply(Metric::Ph, 4.12f, c));
}

static void test_without_calibration_value_is_raw() {
    TEST_ASSERT_EQUAL_FLOAT(25.5f, calibration::apply(Metric::Temperature, 25.5f, Coefficients()));
}

static void test_fault_codes_are_not_calibrated() {
    Coefficients c{2.0f, 200.0f};
    TEST_ASSERT_EQUAL_FLOAT(-127, calibration::apply(Metric::Temperature, -127, c));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::apply(Metric::Ph, -1, c));
    TEST_ASSERT_EQUAL_FLOAT(198, calibration::apply(Metric::Temperature, -1, c));
}

static void test_ph_from_voltage() {
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 7.0f, calibration::phRawFromVoltage(1.65f));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::phRawFromVoltage(0.029f));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::phRawFromVoltage(3.28f));
    TEST_ASSERT_GREATER_THAN_FLOAT(0, calibration::phRawFromVoltage(0.031f));
    TEST_ASSERT_LESS_THAN_FLOAT(14, calibration::phRawFromVoltage(3.26f));
}

static void test_level_from_distance() {
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 96, calibration::levelFromDistance(11.6f));
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 0, calibration::levelFromDistance(50));
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 100, calibration::levelFromDistance(10));
    TEST_ASSERT_EQUAL_FLOAT(100, calibration::levelFromDistance(8));
    TEST_ASSERT_EQUAL_FLOAT(0, calibration::levelFromDistance(53));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::levelFromDistance(56));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::levelFromDistance(0));
    TEST_ASSERT_EQUAL_FLOAT(-1, calibration::levelFromDistance(2));
}

static void test_quality_bounds() {
    const struct { Metric metric; float value; Quality expected; } cases[] = {
        {Metric::Temperature, 0, Quality::Valid},     {Metric::Temperature, 50, Quality::Valid},
        {Metric::Temperature, -0.1f, Quality::Invalid}, {Metric::Temperature, 50.1f, Quality::Invalid},
        {Metric::Temperature, -127, Quality::Invalid}, {Metric::Temperature, 85, Quality::Invalid},
        {Metric::Ph, 0, Quality::Valid},              {Metric::Ph, 14, Quality::Valid},
        {Metric::Ph, -1, Quality::Invalid},           {Metric::Ph, 14.1f, Quality::Invalid},
        {Metric::Level, 0, Quality::Valid},           {Metric::Level, 100, Quality::Valid},
        {Metric::Level, -1, Quality::Invalid},        {Metric::Level, 100.1f, Quality::Invalid},
        {Metric::Leak, 1, Quality::Valid},            {Metric::Temperature, NAN, Quality::Invalid},
    };
    for (const auto& c : cases) TEST_ASSERT_TRUE(quality::classify(c.metric, c.value) == c.expected);
}

static void test_sanitize() {
    const float inf = std::numeric_limits<float>::infinity();
    TEST_ASSERT_EQUAL_FLOAT(-127, quality::sanitize(Metric::Temperature, NAN));
    TEST_ASSERT_EQUAL_FLOAT(-1, quality::sanitize(Metric::Ph, inf));
    TEST_ASSERT_EQUAL_FLOAT(-1, quality::sanitize(Metric::Level, -inf));
    TEST_ASSERT_EQUAL_FLOAT(-127, quality::sanitize(Metric::Temperature, 1e9f));
    TEST_ASSERT_EQUAL_FLOAT(60, quality::sanitize(Metric::Temperature, 60));
}

static void test_state_priority() {
    Cycle c = normalCycle();
    TEST_ASSERT_TRUE(evaluator::evaluate(c, profile(), true) == NodeState::Normal);
    c.ph = 8.0f;
    TEST_ASSERT_TRUE(evaluator::evaluate(c, profile(), true) == NodeState::Deviation);
    c.temp = -127;
    TEST_ASSERT_TRUE(evaluator::evaluate(c, profile(), true) == NodeState::SensorFault);
    TEST_ASSERT_TRUE(evaluator::evaluate(c, profile(), false) == NodeState::NotConfigured);
    c.leak = true;
    TEST_ASSERT_TRUE(evaluator::evaluate(c, profile(), false) == NodeState::Leak);
}

static void test_limits_are_inclusive_and_optional() {
    Cycle c = normalCycle();
    c.temp = 27;
    TEST_ASSERT_FALSE(evaluator::hasDeviation(c, profile()));
    c.temp = 27.1f;
    TEST_ASSERT_TRUE(evaluator::hasDeviation(c, profile()));
    TEST_ASSERT_FALSE(evaluator::hasDeviation(c, Limits()));
}

static void test_invalid_value_is_not_a_deviation() {
    Cycle c = normalCycle();
    c.temp = -127;
    TEST_ASSERT_FALSE(evaluator::hasDeviation(c, profile()));
    TEST_ASSERT_TRUE(evaluator::hasFault(c));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_one_point_calibration);
    RUN_TEST(test_two_point_calibration);
    RUN_TEST(test_without_calibration_value_is_raw);
    RUN_TEST(test_fault_codes_are_not_calibrated);
    RUN_TEST(test_ph_from_voltage);
    RUN_TEST(test_level_from_distance);
    RUN_TEST(test_quality_bounds);
    RUN_TEST(test_sanitize);
    RUN_TEST(test_state_priority);
    RUN_TEST(test_limits_are_inclusive_and_optional);
    RUN_TEST(test_invalid_value_is_not_a_deviation);
    return UNITY_END();
}
