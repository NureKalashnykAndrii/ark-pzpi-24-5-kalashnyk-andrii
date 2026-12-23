// Буфер, час, повторні спроби.
#include <unity.h>

#include "Clock.h"
#include "MeasurementBuffer.h"
#include "RetryPolicy.h"

void setUp() {}
void tearDown() {}

constexpr int64_t T0 = 1798020000;  // 2026-12-23T10:00:00Z

static Cycle at(int64_t uptimeS) {
    Cycle c;
    c.uptimeS = uptimeS;
    return c;
}

static void test_order_is_oldest_first() {
    Cycle storage[3];
    MeasurementBuffer b(storage, 3);
    for (int i = 1; i <= 3; i++) b.push(at(i));
    TEST_ASSERT_EQUAL(3, b.size());
    for (int i = 0; i < 3; i++) TEST_ASSERT_EQUAL_INT64(i + 1, b.at(i).uptimeS);
    TEST_ASSERT_EQUAL(0, b.lost());
}

static void test_overflow_drops_oldest_and_counts() {
    Cycle storage[3];
    MeasurementBuffer b(storage, 3);
    for (int i = 1; i <= 5; i++) b.push(at(i));
    TEST_ASSERT_EQUAL(3, b.size());
    TEST_ASSERT_EQUAL(2, b.lost());
    TEST_ASSERT_EQUAL_INT64(3, b.at(0).uptimeS);
    TEST_ASSERT_EQUAL_INT64(5, b.at(2).uptimeS);
}

static void test_remove_only_confirmed() {
    Cycle storage[4];
    MeasurementBuffer b(storage, 4);
    for (int i = 1; i <= 4; i++) b.push(at(i));
    b.removeConfirmed(2);
    TEST_ASSERT_EQUAL(2, b.size());
    TEST_ASSERT_EQUAL_INT64(3, b.at(0).uptimeS);
    TEST_ASSERT_EQUAL(0, b.lost());
    b.push(at(5));
    b.push(at(6));
    TEST_ASSERT_EQUAL_INT64(6, b.at(3).uptimeS);
    b.discard(1);
    TEST_ASSERT_EQUAL(1, b.lost());
    b.removeConfirmed(100);
    TEST_ASSERT_EQUAL(0, b.size());
}

static void test_time_is_resolved_once() {
    Cycle storage[4];
    MeasurementBuffer b(storage, 4);
    Clock clock;
    b.push(at(10));
    b.push(at(70));
    b.resolveTime(clock);
    TEST_ASSERT_EQUAL_INT64(0, b.at(0).utcS);

    clock.sync(T0 + 100, 100);
    b.resolveTime(clock);
    TEST_ASSERT_EQUAL_INT64(T0 + 10, b.at(0).utcS);
    TEST_ASSERT_EQUAL_INT64(T0 + 70, b.at(1).utcS);

    // Уточнений час сервера не змінює вже обчислене
    clock.sync(T0 + 205, 200);
    b.push(at(210));
    b.resolveTime(clock);
    TEST_ASSERT_EQUAL_INT64(T0 + 10, b.at(0).utcS);
    TEST_ASSERT_EQUAL_INT64(T0 + 70, b.at(1).utcS);
    TEST_ASSERT_EQUAL_INT64(T0 + 215, b.at(2).utcS);
}

static void test_neighbour_cycles_have_different_time() {
    Cycle storage[4];
    MeasurementBuffer b(storage, 4);
    Clock clock;
    clock.sync(T0, 0);
    b.push(at(5));
    b.push(at(5));
    b.resolveTime(clock);
    TEST_ASSERT_EQUAL_INT64(b.at(0).utcS + 1, b.at(1).utcS);

    // Буфер надіслано, годинник трохи відстав: час усе одно зростає
    int64_t last = b.at(1).utcS;
    b.removeConfirmed(2);
    clock.sync(T0 + 3, 5);
    b.push(at(6));
    b.resolveTime(clock);
    TEST_ASSERT_GREATER_THAN_INT64(last, b.at(0).utcS);
}

static void test_iso_time() {
    TEST_ASSERT_EQUAL_STRING("2026-12-23T10:00:00Z", timefmt::iso(T0).c_str());
    TEST_ASSERT_EQUAL_STRING("2028-02-29T23:59:59Z", timefmt::iso(1835481599).c_str());
    TEST_ASSERT_EQUAL_STRING("10:00:00", timefmt::clock(T0).c_str());
}

static void test_parse_iso_time() {
    int64_t t = 0;
    TEST_ASSERT_TRUE(timefmt::parseIso("2026-12-23T10:00:00Z", t));
    TEST_ASSERT_EQUAL_INT64(T0, t);
    TEST_ASSERT_TRUE(timefmt::parseIso("2026-12-23T10:00:00.123456Z", t));
    TEST_ASSERT_EQUAL_INT64(T0, t);
    TEST_ASSERT_TRUE(timefmt::parseIso("2026-12-23T12:00:00+02:00", t));
    TEST_ASSERT_EQUAL_INT64(T0, t);
    TEST_ASSERT_FALSE(timefmt::parseIso("2026-12-23T10:00:00", t));
    TEST_ASSERT_FALSE(timefmt::parseIso("2026-13-23T10:00:00Z", t));
    TEST_ASSERT_FALSE(timefmt::parseIso("", t));
}

static void test_retry_pauses() {
    RetryPolicy r;
    TEST_ASSERT_TRUE(r.ready(0));
    const int expected[] = {5, 10, 20, 40, 60, 60};
    int64_t now = 1000;
    for (int pause : expected) {
        r.onFailure(now);
        TEST_ASSERT_EQUAL(pause, r.delayS());
        TEST_ASSERT_FALSE(r.ready(now + pause * 1000 - 1));
        TEST_ASSERT_TRUE(r.ready(now + pause * 1000));
        now += pause * 1000;
    }
    r.reset();
    TEST_ASSERT_TRUE(r.ready(now));
    r.onFailure(now);
    TEST_ASSERT_EQUAL(5, r.delayS());
    r.onUnauthorized(now);
    TEST_ASSERT_EQUAL(60, r.delayS());
}

static void test_status_classification() {
    TEST_ASSERT_TRUE(classifyStatus(200) == Outcome::Ok);
    TEST_ASSERT_TRUE(classifyStatus(401) == Outcome::Unauthorized);
    TEST_ASSERT_TRUE(classifyStatus(422) == Outcome::Rejected);
    const int retry[] = {-11, -1, 0, 404, 500, 502, 503};
    for (int code : retry) TEST_ASSERT_TRUE(classifyStatus(code) == Outcome::Retry);
}

static void test_eco_sends_every_second_cycle() {
    TEST_ASSERT_TRUE(dueToSend(false, 1, NodeState::Normal));
    TEST_ASSERT_FALSE(dueToSend(true, 1, NodeState::Normal));
    TEST_ASSERT_TRUE(dueToSend(true, 2, NodeState::Normal));
    TEST_ASSERT_TRUE(dueToSend(true, 1, NodeState::Leak));
    TEST_ASSERT_TRUE(dueToSend(true, 1, NodeState::Deviation));
    TEST_ASSERT_TRUE(dueToSend(true, 1, NodeState::SensorFault));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_order_is_oldest_first);
    RUN_TEST(test_overflow_drops_oldest_and_counts);
    RUN_TEST(test_remove_only_confirmed);
    RUN_TEST(test_time_is_resolved_once);
    RUN_TEST(test_neighbour_cycles_have_different_time);
    RUN_TEST(test_iso_time);
    RUN_TEST(test_parse_iso_time);
    RUN_TEST(test_retry_pauses);
    RUN_TEST(test_status_classification);
    RUN_TEST(test_eco_sends_every_second_cycle);
    return UNITY_END();
}
