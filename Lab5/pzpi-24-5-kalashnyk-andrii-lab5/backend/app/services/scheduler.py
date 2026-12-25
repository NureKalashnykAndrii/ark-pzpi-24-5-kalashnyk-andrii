"""Планувальник фонових задач без сторонніх бібліотек: asyncio-задача, що запускається разом із сервером.

Кожна задача працює у власній сесії БД в окремому потоці, щоб не блокувати обробку запитів.
"""
import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.services import aggregates, backup, llm, notifier, retention

logger = logging.getLogger("aquastar.scheduler")

TICK_S = 30  # як часто планувальник перевіряє, чи настав час задачі


@dataclass(frozen=True)
class Job:
    """Фонова задача: функція (db, now) → результат і період запуску."""

    func: Callable[[Session, datetime], dict]
    period_s: int
    description: str


JOBS: dict[str, Job] = {
    "notify": Job(notifier.repeat_due, 60, "Повтор сповіщень про непідтверджені події"),
    "rollup": Job(aggregates.rollup, 3600, "Перерахунок агрегатів за останні 48 год"),
    "llm": Job(llm.run_pending, 600, "Текстові підсумки для завершених вікон порівняння"),
    "retention": Job(retention.run, 86400, "Очищення старих сирих показань"),
    "backup": Job(backup.create, 86400, "Резервна копія БД"),
}


def run_job(name: str, now: datetime | None = None) -> dict:
    """Виконує задачу у власній сесії БД."""
    now = now or datetime.now(timezone.utc)
    with SessionLocal() as db:
        return JOBS[name].func(db, now)


async def run_forever() -> None:
    """Нескінченний цикл: кожні TICK_S секунд запускає задачі, для яких настав час.

    Перший запуск кожної задачі - через її період після старту сервера.
    """
    loop = asyncio.get_running_loop()
    next_run = {name: loop.time() + job.period_s for name, job in JOBS.items()}
    logger.info("Планувальник запущено: %s", ", ".join(JOBS))
    while True:
        await asyncio.sleep(TICK_S)
        for name, job in JOBS.items():
            if loop.time() < next_run[name]:
                continue
            next_run[name] = loop.time() + job.period_s
            try:
                result = await asyncio.to_thread(run_job, name)
                logger.info("Задача %s виконана: %s", name, result)
            except Exception:  # одна невдала задача не повинна зупиняти планувальник
                logger.exception("Задача %s завершилася помилкою", name)
