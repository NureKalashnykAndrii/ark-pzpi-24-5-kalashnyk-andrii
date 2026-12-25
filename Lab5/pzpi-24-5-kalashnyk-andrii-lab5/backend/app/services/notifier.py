"""Сповіщення власника про події. Зараз - запис у лог сервера; push у мобільний застосунок
підключається заміною реалізації Notifier."""
import logging
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Event, User
from app.services import settings as settings_service
from app.services.audit import audit

logger = logging.getLogger("aquastar.notify")

EVENT_TITLES = {
    "out_of_range": "вихід за межі",
    "leak": "протікання",
    "sensor_fault": "несправність датчика",
}


class Notifier:
    """Інтерфейс каналу сповіщень."""

    def send(self, user: User, event: Event) -> None:
        raise NotImplementedError


class LogNotifier(Notifier):
    """Пише сповіщення в лог сервера (видно у вікні uvicorn)."""

    def send(self, user: User, event: Event) -> None:
        m = event.measurement
        title = EVENT_TITLES.get(event.type, event.type)
        logger.warning("СПОВІЩЕННЯ: %s — %s %s=%s (для %s)", m.aquarium.name, title, m.metric, m.value, user.email)


# Поточний канал сповіщень; у тестах і надалі (push) його можна підмінити
notifier: Notifier = LogNotifier()


def notify(db: Session, event: Event, now: datetime) -> None:
    """Надсилає сповіщення власнику акваріума, фіксує last_notified_at і запис event.notify в журналі."""
    owner = event.measurement.aquarium.owner
    notifier.send(owner, event)
    event.last_notified_at = now
    audit(db, owner.id, "event.notify", {"event_id": event.id, "type": event.type, "metric": event.measurement.metric})


def repeat_due(db: Session, now: datetime) -> dict:
    """Задача планувальника: повторює сповіщення для непідтверджених і неусунутих подій,
    якщо від останнього минуло більше notify_repeat_min хвилин."""
    threshold = now - timedelta(minutes=settings_service.get_int(db, "notify_repeat_min"))
    query = select(Event).where(
        Event.acknowledged_at.is_(None),
        Event.resolved_at.is_(None),
        or_(Event.last_notified_at.is_(None), Event.last_notified_at <= threshold),
    )
    events = list(db.scalars(query))
    for event in events:
        notify(db, event, now)
    db.commit()
    return {"notified": len(events)}
