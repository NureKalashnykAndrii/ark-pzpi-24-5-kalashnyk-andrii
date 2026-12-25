"""Короткий текстовий підсумок змін параметрів після обслуговування.

Основний шлях - мовна модель Google Gemini (REST generateContent). Запасний - шаблон з тих самих цифр:
коли немає ключа, усі моделі (основна і запасні) не відповіли після повторних спроб, помилка ключа
чи запиту або вичерпано добовий ліміт звернень.
У модель передаються лише тип обслуговування та агреговані цифри - без примітки, імен та email.
"""
import json
import logging
import time
from datetime import datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AuditLog, MaintenanceRecord
from app.services import comparison
from app.services import settings as settings_service
from app.services.audit import audit
from app.services.errors import Conflict
from app.services.summary_numbers import format_metrics, format_value, localize

logger = logging.getLogger("aquastar.llm")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM_PROMPT = {
    "uk": (
        "Ти — помічник системи моніторингу акваріума. За наданими цифрами напиши українською 3–5 речень про те, "
        "як змінилися температура, pH і рівень води після обслуговування. Лише факти з цифр. "
        "Числа й одиниці (°C, %) переписуй точно так, як вони подані. "
        "Заборонено: поради з лікування риб, поради з дозування будь-яких речовин, вигадані причини змін."
    ),
    "en": (
        "You are an assistant of an aquarium monitoring system. Using only the given numbers, write 3–5 sentences "
        "in English about how temperature, pH and water level changed after maintenance. Facts only. "
        "Copy numbers and units (°C, %) exactly as given. "
        "Forbidden: fish treatment advice, dosing advice for any substances, invented reasons for the changes."
    ),
}

MAINTENANCE_NAMES = {
    "uk": {"water_change": "підміна води", "filter_cleaning": "чищення фільтра", "other": "інше обслуговування"},
    "en": {"water_change": "water change", "filter_cleaning": "filter cleaning", "other": "other maintenance"},
}
METRIC_NAMES = {
    "uk": {"temperature": "Температура", "ph": "pH", "level": "Рівень води"},
    "en": {"temperature": "Temperature", "ph": "pH", "level": "Water level"},
}


class LlmUnavailable(Exception):
    """Модель недоступна - треба будувати підсумок шаблоном."""


class _AttemptFailed(Exception):
    """Невдала спроба звернення до однієї моделі.

    retryable=True - тимчасова помилка (перевантаження, ліміт, таймаут, мережа): є сенс повторити
    і перейти до запасної моделі. False - помилка ключа чи запиту: повтор нічого не змінить.
    """

    def __init__(self, reason: str, retryable: bool):
        super().__init__(reason)
        self.reason = reason
        self.retryable = retryable


# Коди HTTP, за яких спробу повторюємо (429 - ліміт, 5xx - модель перевантажена або збій сервера)
RETRY_STATUSES = {429, 500, 503, 504}
# Паузи між спробами однієї моделі, с: після 1-ї невдачі - 2 с, після 2-ї - 4 с (разом 3 спроби)
RETRY_DELAYS_S = (2, 4)
ERROR_MESSAGE_MAX = 80


def _model_payload(data: dict, locale: str) -> dict:
    """Дані для моделі: тип обслуговування, вікно і агреговані цифри (жодних персональних даних)."""
    return {
        "maintenance_type": MAINTENANCE_NAMES[locale][data["type"]],
        "window_hours": data["window_hours"],
        "metrics": format_metrics(data["metrics"], locale),
    }


def model_names() -> list[str]:
    """Порядок перебору моделей: основна GEMINI_MODEL, далі запасні з GEMINI_FALLBACK_MODELS (без повторів)."""
    names: list[str] = []
    for name in [settings.gemini_model, *settings.gemini_fallback_models.split(",")]:
        name = name.strip()
        if name and name not in names:
            names.append(name)
    return names


def _error_reason(response) -> str:
    """Код HTTP і коротка частина error.message з відповіді Google (до 80 символів)."""
    try:
        message = str(response.json()["error"]["message"])
    except (KeyError, TypeError, ValueError):
        message = ""
    message = " ".join(message.split())
    if len(message) > ERROR_MESSAGE_MAX:
        message = message[: ERROR_MESSAGE_MAX - 1].rstrip() + "…"
    return f"HTTP {response.status_code}: {message}" if message else f"HTTP {response.status_code}"


def _request_once(model: str, body: dict) -> str:
    """Одна спроба запиту до моделі. Невдача - _AttemptFailed з ознакою, чи варто повторювати."""
    try:
        response = httpx.post(
            GEMINI_URL.format(model=model),
            json=body,
            headers={"x-goog-api-key": settings.gemini_api_key},
            timeout=settings.gemini_timeout_s,
        )
    except httpx.TimeoutException as exc:
        raise _AttemptFailed(f"таймаут: {exc.__class__.__name__}", retryable=True) from exc
    except httpx.HTTPError as exc:
        raise _AttemptFailed(f"мережа: {exc.__class__.__name__}", retryable=True) from exc
    if response.status_code != 200:
        raise _AttemptFailed(_error_reason(response), retryable=response.status_code in RETRY_STATUSES)
    try:
        parts = response.json()["candidates"][0]["content"]["parts"]
        summary = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise _AttemptFailed("неочікувана відповідь", retryable=False) from exc
    if not summary:
        raise _AttemptFailed("порожня відповідь", retryable=False)
    return summary


def _pause(seconds: float) -> None:
    """Пауза між спробами (окрема функція, щоб у тестах її можна було замінити)."""
    time.sleep(seconds)


def call_gemini(payload: dict, locale: str) -> tuple[str, str]:
    """Запит до Gemini з повторами і запасними моделями. Повертає (текст, назва моделі, що відповіла).

    Кожна модель - до 3 спроб з паузами 2 і 4 с, якщо помилка тимчасова (429, 500, 503, 504, таймаут,
    мережа). Модель вичерпала спроби - переходимо до наступної. Помилка ключа чи запиту
    (400/401/403/404 тощо) - одразу LlmUnavailable, без перебору моделей. Усі моделі невдалі -
    LlmUnavailable з причиною останньої невдачі.
    """
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT[locale]}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
        # Мінімальний рівень міркувань: вони не потрібні для переказу цифр і не з'їдають ліміт відповіді
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 2048,
            "thinkingConfig": {"thinkingLevel": "minimal"},
        },
    }
    attempts = len(RETRY_DELAYS_S) + 1
    last_reason = "не задано модель"
    for model in model_names():
        for attempt in range(1, attempts + 1):
            try:
                return _request_once(model, body), model
            except _AttemptFailed as exc:
                last_reason = exc.reason
                logger.warning("Gemini %s, спроба %d/%d: %s", model, attempt, attempts, exc.reason)
                if not exc.retryable:
                    raise LlmUnavailable(exc.reason) from exc
                if attempt < attempts:
                    _pause(RETRY_DELAYS_S[attempt - 1])
        logger.warning("Gemini %s вичерпала спроби, пробуємо наступну модель", model)
    raise LlmUnavailable(last_reason)


def template_summary(data: dict, locale: str) -> str:
    """Запасний підсумок за шаблоном з тих самих цифр."""
    names = METRIC_NAMES[locale]
    hours = data["window_hours"]
    kind = MAINTENANCE_NAMES[locale][data["type"]]
    if locale == "en":
        lines = [f"Comparison of {hours} h before and after {kind}."]
    else:
        lines = [f"Порівняння {hours} год до і після: {kind}."]
    for metric, item in data["metrics"].items():
        before, after = item["before"], item["after"]
        if before is None or after is None:
            lines.append(f"{names[metric]}: not enough data." if locale == "en" else f"{names[metric]}: недостатньо даних.")
            continue
        old, new = (format_value(window["avg"], metric, locale) for window in (before, after))
        delta = format_value(item["delta_avg"], metric, locale, signed=True)
        lines.append(f"{names[metric]}: {'average' if locale == 'en' else 'середнє'} {old} → {new} ({delta}).")
    return " ".join(lines)


def model_calls_today(db: Session, now: datetime) -> int:
    """Скільки разів сьогодні (доба UTC) вже зверталися до моделі - за журналом аудиту."""
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    query = select(func.count()).where(
        AuditLog.action == "llm.summary",
        AuditLog.created_at >= day_start,
        AuditLog.details.like('%"called_model": true%'),
    )
    return db.scalar(query) or 0


def summarize(db: Session, record: MaintenanceRecord, now: datetime, user_id: int | None = None) -> MaintenanceRecord:
    """Будує підсумок для запису обслуговування і зберігає його в llm_summary.

    Вікно порівняння ще не завершене - Conflict. У журнал пишеться, який шлях спрацював
    (user_id - хто запустив вручну; None - планувальник).
    """
    data = comparison.compare(db, record, now)
    if not data["complete"]:
        raise Conflict("Вікно порівняння ще не завершене — підсумок можна отримати пізніше")
    locale = record.aquarium.owner.locale if record.aquarium.owner.locale in SYSTEM_PROMPT else "uk"

    called_model = False
    if not settings.gemini_api_key:
        path = "fallback: немає ключа"
    elif model_calls_today(db, now) >= settings_service.get_int(db, "llm_daily_limit"):
        path = "fallback: вичерпано добовий ліміт"
    else:
        called_model = True
        try:
            summary, model = call_gemini(_model_payload(data, locale), locale)
            record.llm_summary = localize(summary, locale)
            path = f"model: {model}"
        except LlmUnavailable as exc:
            logger.warning("Gemini недоступна: %s", exc)
            path = f"fallback: {exc}"
    if not path.startswith("model:"):
        record.llm_summary = template_summary(data, locale)

    audit(db, user_id, "llm.summary", {"maintenance_id": record.id, "path": path, "called_model": called_model})
    db.commit()
    return record


def run_pending(db: Session, now: datetime, batch_size: int = 20) -> dict:
    """Задача планувальника: підсумки для записів із завершеним вікном і порожнім llm_summary."""
    window = timedelta(hours=settings_service.get_int(db, "comparison_window_h"))
    query = (
        select(MaintenanceRecord)
        .where(MaintenanceRecord.llm_summary.is_(None), MaintenanceRecord.performed_at <= now - window)
        .order_by(MaintenanceRecord.performed_at)
        .limit(batch_size)
    )
    records = list(db.scalars(query))
    for record in records:
        summarize(db, record, now)
    return {"summarized": len(records)}
