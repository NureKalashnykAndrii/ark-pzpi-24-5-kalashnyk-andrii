// Кільцевий буфер циклів, які сервер ще не підтвердив. Пам'ять надає власник.
#pragma once

#include <cstddef>

#include "Clock.h"
#include "Types.h"

class MeasurementBuffer {
public:
    MeasurementBuffer(Cycle* storage, size_t capacity) : storage_(storage), capacity_(capacity) {}

    // Якщо місця немає, витісняє найстаріший цикл.
    void push(const Cycle& cycle);

    size_t size() const { return size_; }
    size_t capacity() const { return capacity_; }
    uint32_t lost() const { return lost_; }

    // 0 — найстаріший цикл.
    const Cycle& at(size_t index) const { return storage_[(head_ + index) % capacity_]; }

    // Сервер підтвердив найстаріші count циклів.
    void removeConfirmed(size_t count);

    // Сервер відхилив їх: повторювати марно, рахуємо як втрачені.
    void discard(size_t count);

    // Обчислює UTC циклам, які його ще не мають. Уже обчислений час не змінюється.
    void resolveTime(Clock& clock);

private:
    Cycle* storage_;
    size_t capacity_;
    size_t head_ = 0;
    size_t size_ = 0;
    uint32_t lost_ = 0;
};
