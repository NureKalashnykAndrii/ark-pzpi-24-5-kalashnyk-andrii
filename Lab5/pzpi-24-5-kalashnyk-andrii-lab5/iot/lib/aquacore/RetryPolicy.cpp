#include "RetryPolicy.h"

Outcome classifyStatus(int httpStatus) {
    if (httpStatus == 200) return Outcome::Ok;
    if (httpStatus == 401) return Outcome::Unauthorized;
    if (httpStatus == 422) return Outcome::Rejected;
    // Решта кодів (зокрема 404 від чужого сервера) не доводить, що дані хибні
    return Outcome::Retry;
}

void RetryPolicy::onFailure(int64_t nowMs) {
    delayS_ = delayS_ == 0 ? FIRST_S : delayS_ * 2;
    if (delayS_ > MAX_S) delayS_ = MAX_S;
    nextAtMs_ = nowMs + delayS_ * 1000LL;
}

void RetryPolicy::onUnauthorized(int64_t nowMs) {
    delayS_ = MAX_S;
    nextAtMs_ = nowMs + delayS_ * 1000LL;
}

void RetryPolicy::reset() {
    delayS_ = 0;
    nextAtMs_ = 0;
}

bool dueToSend(bool eco, uint32_t cyclesSinceSend, NodeState state) {
    return !eco || state != NodeState::Normal || cyclesSinceSend >= 2;
}
