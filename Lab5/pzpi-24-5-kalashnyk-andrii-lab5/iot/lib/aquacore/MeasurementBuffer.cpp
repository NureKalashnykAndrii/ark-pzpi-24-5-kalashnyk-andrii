#include "MeasurementBuffer.h"

void MeasurementBuffer::push(const Cycle& cycle) {
    if (size_ == capacity_) discard(1);
    storage_[(head_ + size_) % capacity_] = cycle;
    size_++;
}

void MeasurementBuffer::removeConfirmed(size_t count) {
    if (count > size_) count = size_;
    head_ = (head_ + count) % capacity_;
    size_ -= count;
}

void MeasurementBuffer::discard(size_t count) {
    if (count > size_) count = size_;
    removeConfirmed(count);
    lost_ += count;
}

void MeasurementBuffer::resolveTime(Clock& clock) {
    if (!clock.synced()) return;
    for (size_t i = 0; i < size_; i++) {
        Cycle& cycle = storage_[(head_ + i) % capacity_];
        if (cycle.utcS == 0) cycle.utcS = clock.stamp(cycle.uptimeS);
    }
}
