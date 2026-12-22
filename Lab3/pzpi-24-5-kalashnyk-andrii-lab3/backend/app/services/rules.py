"""Правила системи: перевірка нового показання і створення подій
(вихід за межі профілю, протікання, несправність датчика)."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Event, Measurement
from app.services import events as events_service
from app.services import settings as settings_service


def _last_readings(db: Session, m: Measurement, count: int, usable_only: bool) -> list[Measurement]:
    """Останні count показань параметра акваріума до поточного включно (найновіші спочатку)."""
    query = select(Measurement).where(
        Measurement.aquarium_id == m.aquarium_id,
        Measurement.metric == m.metric,
        Measurement.measured_at <= m.measured_at,
    )
    if usable_only:
        query = query.where(Measurement.quality != "invalid")
    return list(db.scalars(query.order_by(Measurement.measured_at.desc()).limit(count)))


def check_measurement(db: Session, m: Measurement, now: datetime) -> list[Event]:
    """Застосовує правила до показання з уже визначеною якістю. Повертає створені події.

    Однакова відкрита подія (для того ж акваріума, типу і параметра) не дублюється.
    """
    created: list[Event] = []

    def raise_event(event_type: str) -> None:
        if events_service.find_open(db, m.aquarium_id, event_type, m.metric) is None:
            created.append(events_service.create(db, m, event_type, now))

    if m.metric == "leak":
        # Протікання — подія одразу, без підтвердження кількома показаннями
        if m.quality != "invalid" and m.value == 1:
            raise_event("leak")
        return created

    # Несправність датчика: fault_consecutive недостовірних показань поспіль
    if m.quality == "invalid":
        need = settings_service.get_int(db, "fault_consecutive")
        last = _last_readings(db, m, need, usable_only=False)
        if len(last) == need and all(r.quality == "invalid" for r in last):
            raise_event("sensor_fault")
        return created  # недостовірні показання не беруть участі в перевірці меж

    # Вихід за межі: rule_consecutive не-invalid показань поспіль поза межами профілю
    profile = m.aquarium.profile
    if profile is None:
        return created
    need = settings_service.get_int(db, "rule_consecutive")
    last = _last_readings(db, m, need, usable_only=True)
    if len(last) == need and all(not events_service.in_bounds(profile, m.metric, r.value) for r in last):
        raise_event("out_of_range")
    return created
