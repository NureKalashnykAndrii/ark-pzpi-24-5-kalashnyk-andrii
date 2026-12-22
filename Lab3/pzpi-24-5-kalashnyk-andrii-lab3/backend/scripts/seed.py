"""Наповнення БД тестовими даними для демонстрації.

Запуск з папки backend:  python -m scripts.seed
Скрипт можна запускати повторно: спочатку він очищає всі таблиці (system_settings лише доповнює значеннями за замовчуванням).

Показання проходять через той самий сервіс, що й дані від ESP32 (контроль якості + правила), тому
якість, події та сповіщення з'являються природно. Наприкінці перераховуються агрегати.
"""
import math
import random
from datetime import datetime, timedelta, timezone

from itertools import groupby

from sqlalchemy import text

from app.crud.calibrations import coefficients
from app.database import SessionLocal
from app.models import Aquarium, Calibration, Device, LimitProfile, MaintenanceRecord, User
from app.security import generate_device_key, generate_qr_token, hash_device_key, hash_password
from app.services import aggregates
from app.services.audit import audit
from app.services.measurements import process_rows
from app.services.settings import REGISTRY

STEP = timedelta(minutes=10)  # крок показань
DAYS = 3  # за скільки останніх днів генеруються показання

# Таблиці, які очищаються перед наповненням (від дочірніх до батьківських — через зовнішні ключі)
TABLES = [
    "events", "measurement_aggregates", "measurements", "calibrations", "maintenance_records",
    "devices", "aquariums", "limit_profiles", "audit_log", "users",
]

# Системні параметри за замовчуванням (ті самі, що створює міграція)
DEFAULT_SETTINGS = {key: str(spec.default) for key, spec in REGISTRY.items()}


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
    device: Device,
    base: dict,
    ph_cal: tuple[float, float] | None,
    now: datetime,
    effects: list[tuple[datetime, dict]] = (),
    overrides: dict[tuple[str, datetime], float] | None = None,
) -> list[dict]:
    """Генерує показання за останні DAYS днів (до моменту now) кожні 10 хв з добовими коливаннями й шумом.

    ph_cal — (slope, offset) калібрування pH: сире значення обчислюється зворотною формулою.
    effects — (час, {параметр: зсув}): вплив обслуговування, що згасає приблизно за пів доби.
    overrides — {(параметр, час): значення}: аномалії для демонстрації подій.
    """
    overrides = overrides or {}
    rnd = random.Random(device.id)
    start = now - timedelta(days=DAYS)
    rows = []
    t = start
    while t <= now:
        day_phase = 2 * math.pi * (t.hour * 60 + t.minute) / 1440  # добовий цикл
        temp = base["temp"] + 0.6 * math.sin(day_phase - math.pi / 2) + rnd.gauss(0, 0.08)
        ph = base["ph"] + 0.08 * math.sin(day_phase) + rnd.gauss(0, 0.02)
        level = base["level"] - 2.0 * ((t - start) / timedelta(days=DAYS)) + rnd.gauss(0, 0.2)  # вода випаровується
        for when, shift in effects:
            if t > when:
                fade = math.exp(-((t - when) / timedelta(hours=8)))
                temp += shift.get("temp", 0) * fade
                ph += shift.get("ph", 0) * fade
                level += shift.get("level", 0)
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
            if (metric, t) in overrides:
                value = overrides[(metric, t)]
                raw = None if raw is None else value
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


def nearest_slot(hours_ago: float, now: datetime) -> datetime:
    """Час найближчого 10-хвилинного показання, що було hours_ago годин тому (сітка рахується від now)."""
    start = now - timedelta(days=DAYS)
    target = now - timedelta(hours=hours_ago)
    steps = int((target - start) / STEP)
    return start + steps * STEP


def anomalies(metric: str, hours_ago: float, values: list[float], now: datetime) -> dict:
    """Кілька показань поспіль із заданими значеннями, починаючи з hours_ago годин тому."""
    first = nearest_slot(hours_ago, now)
    return {(metric, first + i * STEP): v for i, v in enumerate(values)}


def ingest(db, rows: list[dict]) -> int:
    """Проганяє показання через сервіс обробки по одному часовому зрізу (як надсилав би вузол).

    Повертає кількість створених подій. Час події = час показання.
    """
    rows.sort(key=lambda r: r["measured_at"])
    created = 0
    for measured_at, group in groupby(rows, key=lambda r: r["measured_at"]):
        created += process_rows(db, list(group), measured_at)[1]
    return created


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

        water_change_at = now - timedelta(days=2, hours=3)
        filter_at = now - timedelta(days=1, hours=5)
        top_up_at = now - timedelta(hours=10)
        db.add_all([
            MaintenanceRecord(aquarium_id=fresh.id, type="water_change", performed_at=water_change_at,
                              note="Підміна 25% води"),
            MaintenanceRecord(aquarium_id=fresh.id, type="filter_cleaning", performed_at=filter_at,
                              note="Промивання губки фільтра"),
            MaintenanceRecord(aquarium_id=marine.id, type="other", performed_at=top_up_at,
                              note="Долив осмосу"),
        ])

        # Аномалії: перегрів 4 показання поспіль (out_of_range), обрив датчика −127 (sensor_fault),
        # pH морського нижче меж (out_of_range), одне протікання (leak)
        fresh_overrides = anomalies("temperature", 20, [28.1, 28.3, 28.4, 28.2], now)
        fresh_overrides |= anomalies("temperature", 8, [-127.0, -127.0, -127.0], now)
        marine_overrides = anomalies("ph", 30, [7.8, 7.75, 7.8], now)
        marine_overrides |= anomalies("leak", 6, [1.0], now)

        rows = generate_series(
            fresh_dev, {"temp": 25.5, "ph": 7.0, "level": 96.0}, coefficients(ph_cal), now,
            effects=[(water_change_at, {"temp": -0.8, "ph": 0.15, "level": 3.0}), (filter_at, {"ph": -0.05})],
            overrides=fresh_overrides,
        )
        rows += generate_series(
            marine_dev, {"temp": 25.2, "ph": 8.2, "level": 97.0}, None, now,
            effects=[(top_up_at, {"level": 2.0})], overrides=marine_overrides,
        )
        print(f"Обробка {len(rows)} показань (контроль якості та правила)...")
        events_created = ingest(db, rows)
        for dev in (fresh_dev, marine_dev):
            dev.last_seen_at = max(r["measured_at"] for r in rows)
        aggregates.recompute(db, now - timedelta(days=DAYS + 1), now + timedelta(hours=1))

        # Кілька записів журналу аудиту, як після звичайної роботи
        audit(db, demo.id, "auth.register")
        audit(db, demo.id, "auth.login")
        audit(db, None, "auth.login_failed", {"email": "demo@aquastar.local", "reason": "невірні дані"})
        db.commit()

        print("Тестові дані створено.")
        print(f"  Показань: {len(rows)}, подій: {events_created}")
        print("  Адміністратор: admin@aquastar.local / Admin12345")
        print("  Користувач:    demo@aquastar.local / Demo12345")
        print(f"  Ключ вузла '{fresh_dev.name}' (id={fresh_dev.id}): {fresh_key}")
        print(f"  Ключ вузла '{marine_dev.name}' (id={marine_dev.id}): {marine_key}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
