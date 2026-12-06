"""Наповнення БД тестовими даними для демонстрації.

Запуск з папки backend:  python -m scripts.seed
Скрипт можна запускати повторно: спочатку він очищає всі таблиці (system_settings лише доповнює значеннями за замовчуванням).
"""
import math
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert, select, text

from app.crud.calibrations import coefficients
from app.database import SessionLocal
from app.models import (
    Aquarium,
    Calibration,
    Device,
    Event,
    LimitProfile,
    MaintenanceRecord,
    Measurement,
    User,
)
from app.security import generate_device_key, generate_qr_token, hash_device_key, hash_password

STEP = timedelta(minutes=10)  # крок показань
DAYS = 3  # за скільки останніх днів генеруються показання

# Таблиці, які очищаються перед наповненням (від дочірніх до батьківських — через зовнішні ключі)
TABLES = [
    "events", "measurements", "calibrations", "maintenance_records",
    "devices", "aquariums", "limit_profiles", "audit_log", "users",
]

# Системні параметри за замовчуванням (ті самі, що створює міграція)
DEFAULT_SETTINGS = {
    "default_interval_s": "60",
    "raw_retention_days": "90",
    "calibration_interval_days": "30",
    "llm_daily_limit": "50",
}


def clear(db) -> None:
    """Очищає таблиці, скидає лічильники id і відновлює системні параметри.

    Використовується DELETE, а не TRUNCATE … CASCADE: каскадний TRUNCATE очистив би й system_settings
    (у неї є зовнішній ключ на users), а в Docker на Windows ще й працює кілька секунд.
    """
    db.execute(text("UPDATE system_settings SET updated_by = NULL"))
    for table in TABLES:
        db.execute(text(f"DELETE FROM {table}"))
        db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), 1, false)"))
    for key, value in DEFAULT_SETTINGS.items():
        db.execute(
            text("INSERT INTO system_settings (key, value) VALUES (:key, :value) ON CONFLICT (key) DO NOTHING"),
            {"key": key, "value": value},
        )


def make_user(db, email: str, password: str, full_name: str, role: str) -> User:
    """Створює користувача з уже наданою згодою на обробку даних."""
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role=role,
        consent_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    return user


def make_device(db, aquarium: Aquarium, name: str) -> tuple[Device, str]:
    """Створює вузол і повертає його разом із відкритим ключем."""
    key = generate_device_key()
    device = Device(aquarium_id=aquarium.id, name=name, api_key_hash=hash_device_key(key), firmware_version="1.0.0")
    db.add(device)
    db.flush()
    return device, key


def generate_series(
    device: Device, base: dict, ph_cal: tuple[float, float] | None, now: datetime
) -> list[dict]:
    """Генерує показання за останні DAYS днів (до моменту now) кожні 10 хв з добовими коливаннями й шумом.

    ph_cal — (slope, offset) калібрування pH: сире значення обчислюється зворотною формулою.
    """
    rnd = random.Random(device.id)
    start = now - timedelta(days=DAYS)
    rows = []
    t = start
    while t <= now:
        day_phase = 2 * math.pi * (t.hour * 60 + t.minute) / 1440  # добовий цикл
        temp = base["temp"] + 0.6 * math.sin(day_phase - math.pi / 2) + rnd.gauss(0, 0.08)
        ph = base["ph"] + 0.08 * math.sin(day_phase) + rnd.gauss(0, 0.02)
        level = base["level"] - 2.0 * ((t - start) / timedelta(days=DAYS)) + rnd.gauss(0, 0.2)  # вода випаровується
        if ph_cal:
            slope, offset = ph_cal
            raw_ph = (ph - offset) / slope
        else:
            raw_ph = ph
        values = {
            "temperature": (temp, temp - 0.3),
            "ph": (ph, raw_ph),
            "level": (level, None),
            "leak": (0, None),
        }
        for metric, (value, raw) in values.items():
            rows.append(
                {
                    "device_id": device.id,
                    "aquarium_id": device.aquarium_id,
                    "metric": metric,
                    "value": round(value, 3),
                    "raw_value": None if raw is None else round(raw, 3),
                    "measured_at": t,
                }
            )
        t += STEP
    return rows


def add_anomaly(db, device: Device, metric: str, measured_at: datetime, value: float) -> None:
    """Підміняє одне показання значенням поза межами та створює для нього подію out_of_range."""
    m = db.scalar(
        select(Measurement).where(
            Measurement.device_id == device.id, Measurement.metric == metric, Measurement.measured_at == measured_at
        )
    )
    m.value = value
    if m.raw_value is not None:
        m.raw_value = value
    db.flush()
    db.add(Event(measurement_id=m.id, type="out_of_range"))


def nearest_slot(hours_ago: float, now: datetime) -> datetime:
    """Час найближчого 10-хвилинного показання, що було hours_ago годин тому (сітка рахується від now)."""
    start = now - timedelta(days=DAYS)
    target = now - timedelta(hours=hours_ago)
    steps = int((target - start) / STEP)
    return start + steps * STEP


def main() -> None:
    """Наповнює БД і друкує облікові дані та ключі вузлів."""
    # Один спільний момент «зараз» для всіх функцій — інакше за час вставки сітка часу може зсунутися
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    db = SessionLocal()
    try:
        clear(db)
        make_user(db, "admin@aquastar.local", "Admin12345", "Адміністратор AquaStar", "admin")
        demo = make_user(db, "demo@aquastar.local", "Demo12345", "Демо Користувач", "user")

        fresh_profile = LimitProfile(
            owner_id=demo.id, name="Тропічний прісний",
            temp_min=24.0, temp_max=27.0, ph_min=6.5, ph_max=7.5, level_min=85.0, level_max=100.0,
        )
        marine_profile = LimitProfile(
            owner_id=demo.id, name="Морський риф",
            temp_min=24.0, temp_max=26.5, ph_min=8.0, ph_max=8.4, level_min=90.0, level_max=100.0,
        )
        db.add_all([fresh_profile, marine_profile])
        db.flush()

        fresh = Aquarium(owner_id=demo.id, profile_id=fresh_profile.id, name="Прісний 120 л",
                         volume_l=120, water_type="fresh", qr_token=generate_qr_token())
        marine = Aquarium(owner_id=demo.id, profile_id=marine_profile.id, name="Морський 200 л",
                          volume_l=200, water_type="marine", qr_token=generate_qr_token())
        db.add_all([fresh, marine])
        db.flush()

        fresh_dev, fresh_key = make_device(db, fresh, "ESP32 прісний")
        marine_dev, marine_key = make_device(db, marine, "ESP32 морський")

        # Двоточкове калібрування pH на прісному акваріумі (буфери pH 7.00 і 4.00)
        ph_cal = Calibration(device_id=fresh_dev.id, metric="ph", ref1=7.0, raw1=7.15, ref2=4.0, raw2=4.12,
                             performed_at=now - timedelta(days=DAYS + 1))
        db.add(ph_cal)
        db.flush()

        rows = generate_series(fresh_dev, {"temp": 25.5, "ph": 7.0, "level": 97.0}, coefficients(ph_cal), now)
        rows += generate_series(marine_dev, {"temp": 25.2, "ph": 8.2, "level": 98.0}, None, now)
        # Вставка пачками по 1000 рядків одним запросом — набагато швидше, ніж по одному
        for i in range(0, len(rows), 1000):
            db.execute(insert(Measurement).values(rows[i:i + 1000]))
        for dev in (fresh_dev, marine_dev):
            dev.last_seen_at = max(r["measured_at"] for r in rows)

        # Дві точки поза межами — для демонстрації подій
        add_anomaly(db, fresh_dev, "temperature", nearest_slot(20, now), 28.3)
        add_anomaly(db, marine_dev, "ph", nearest_slot(30, now), 7.8)

        db.add_all([
            MaintenanceRecord(aquarium_id=fresh.id, type="water_change", performed_at=now - timedelta(days=2, hours=3),
                              note="Підміна 25% води"),
            MaintenanceRecord(aquarium_id=fresh.id, type="filter_cleaning", performed_at=now - timedelta(days=1, hours=5),
                              note="Промивання губки фільтра"),
            MaintenanceRecord(aquarium_id=marine.id, type="other", performed_at=now - timedelta(hours=10),
                              note="Долив осмосу"),
        ])
        db.commit()

        print("Тестові дані створено.")
        print(f"  Показань: {len(rows)}")
        print("  Адміністратор: admin@aquastar.local / Admin12345")
        print("  Користувач:    demo@aquastar.local / Demo12345")
        print(f"  Ключ вузла '{fresh_dev.name}' (id={fresh_dev.id}): {fresh_key}")
        print(f"  Ключ вузла '{marine_dev.name}' (id={marine_dev.id}): {marine_key}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
