"""Контроль якості показань: valid, suspect (підозріле) або invalid (недостовірне)."""
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Measurement

# Фізично можливі значення. DS18B20 при обриві дає −127 °C, при збої живлення — 85 °C
PHYSICAL_RANGE: dict[str, tuple[float, float]] = {
    "temperature": (0.0, 50.0),
    "ph": (0.0, 14.0),
    "level": (0.0, 100.0),
}
# Різкий стрибок відносно попереднього показання — підозріло
JUMP_LIMIT: dict[str, float] = {"temperature": 2.0, "ph": 0.5, "level": 15.0}
JUMP_WINDOW = timedelta(minutes=15)
# «Застигле» значення: стільки однакових показань поспіль — підозріло (датчик міг зависнути)
STUCK_COUNT = 30
STUCK_METRICS = ("temperature", "ph")


def _previous_usable(db: Session, m: Measurement) -> Measurement | None:
    """Попереднє за часом не-invalid показання того ж акваріума і параметра."""
    query = (
        select(Measurement)
        .where(
            Measurement.aquarium_id == m.aquarium_id,
            Measurement.metric == m.metric,
            Measurement.measured_at < m.measured_at,
            Measurement.quality != "invalid",
        )
        .order_by(Measurement.measured_at.desc())
        .limit(1)
    )
    return db.scalar(query)


def _is_stuck(db: Session, m: Measurement) -> bool:
    """Останні STUCK_COUNT показань (включно з поточним) абсолютно однакові."""
    query = (
        select(Measurement.value)
        .where(
            Measurement.aquarium_id == m.aquarium_id,
            Measurement.metric == m.metric,
            Measurement.measured_at <= m.measured_at,
        )
        .order_by(Measurement.measured_at.desc())
        .limit(STUCK_COUNT)
    )
    values = list(db.scalars(query))
    return len(values) == STUCK_COUNT and len(set(values)) == 1


def classify(db: Session, m: Measurement) -> str:
    """Визначає якість показання. Попередні показання мають бути вже збережені (flush)."""
    value = float(m.value)
    if m.metric == "leak":
        return "valid" if value in (0.0, 1.0) else "invalid"

    low, high = PHYSICAL_RANGE[m.metric]
    if not low <= value <= high:
        return "invalid"

    previous = _previous_usable(db, m)
    if previous is not None and m.measured_at - previous.measured_at <= JUMP_WINDOW:
        if abs(Decimal(m.value) - previous.value) > Decimal(str(JUMP_LIMIT[m.metric])):
            return "suspect"

    if m.metric in STUCK_METRICS and _is_stuck(db, m):
        return "suspect"
    return "valid"
