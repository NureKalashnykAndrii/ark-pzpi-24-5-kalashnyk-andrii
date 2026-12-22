"""Резервні копії: JSON усіх таблиць у gzip-файлі, створення, список, імпорт і відновлення.

Фото (папка media/) у копію не входять.
"""
import gzip
import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import DateTime, Numeric, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base
from app.models import User
from app.services import settings as settings_service
from app.services.audit import audit
from app.services.errors import InvalidValue, NotFound

FORMAT = "aquastar-backup"
FORMAT_VERSION = 1
# Порядок важливий: батьківські таблиці раніше за дочірні (зовнішні ключі)
TABLE_ORDER = [
    "users", "system_settings", "audit_log", "limit_profiles", "aquariums", "devices",
    "calibrations", "measurements", "events", "maintenance_records", "measurement_aggregates",
]
# Лише безпечні імена файлів: без шляхів і «..»
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.json\.gz$")


def json_value(value):
    """Значення стовпця → JSON (дати в ISO 8601, Decimal — рядком, щоб не втратити точність)."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _db_value(column, value):
    """Значення з JSON → тип стовпця БД."""
    if value is None:
        return None
    if isinstance(column.type, DateTime):
        return datetime.fromisoformat(value)
    if isinstance(column.type, Numeric):
        return Decimal(value)
    return value


def backup_dir() -> Path:
    """Папка копій (створюється за потреби)."""
    path = settings.backup_path
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_path(name: str) -> Path:
    """Шлях до файла копії за ім'ям; неприпустиме ім'я — InvalidValue."""
    if not NAME_RE.match(name) or ".." in name:
        raise InvalidValue("Неприпустиме ім'я файла копії")
    return backup_dir() / name


def existing_path(name: str) -> Path:
    """Шлях до наявного файла копії або NotFound."""
    path = safe_path(name)
    if not path.is_file():
        raise NotFound("Копію не знайдено")
    return path


def dump(db: Session, now: datetime) -> dict:
    """Знімок усіх таблиць у вигляді словника."""
    revision = db.scalar(text("SELECT version_num FROM alembic_version"))
    tables = {}
    for name in TABLE_ORDER:
        table = Base.metadata.tables[name]
        rows = db.execute(select(table).order_by(*table.primary_key.columns)).mappings()
        tables[name] = [{k: json_value(v) for k, v in row.items()} for row in rows]
    return {"format": FORMAT, "version": FORMAT_VERSION, "created_at": now.isoformat(), "alembic_revision": revision, "tables": tables}


def info(path: Path) -> dict:
    """Ім'я, розмір і дата файла копії."""
    stat = path.stat()
    return {"name": path.name, "size_bytes": stat.st_size, "modified_at": datetime.fromtimestamp(stat.st_mtime).astimezone()}


def list_backups() -> list[dict]:
    """Копії, найновіші спочатку."""
    files = [p for p in backup_dir().glob("*.json.gz") if p.is_file()]
    return [info(p) for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)]


def prune(keep: int) -> list[str]:
    """Лишає лише keep найновіших копій, решту видаляє. Повертає імена видалених."""
    removed = []
    for item in list_backups()[keep:]:
        (backup_dir() / item["name"]).unlink()
        removed.append(item["name"])
    return removed


def create(db: Session, now: datetime, user_id: int | None = None) -> dict:
    """Створює копію aquastar-YYYYMMDD-HHMMSS.json.gz і видаляє найстаріші понад backup_keep."""
    path = backup_dir() / f"aquastar-{now:%Y%m%d-%H%M%S}.json.gz"
    data = json.dumps(dump(db, now), ensure_ascii=False).encode("utf-8")
    path.write_bytes(gzip.compress(data))
    removed = prune(settings_service.get_int(db, "backup_keep"))
    audit(db, user_id, "backup.create", {"name": path.name, "removed": removed})
    db.commit()
    return {**info(path), "removed": removed}


def load(raw: bytes) -> dict:
    """Розпаковує і перевіряє вміст копії; зіпсований файл — InvalidValue."""
    try:
        data = json.loads(gzip.decompress(raw).decode("utf-8"))
    except (OSError, EOFError, ValueError) as exc:
        raise InvalidValue("Файл не є резервною копією AquaStar (gzip з JSON)") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("tables"), dict):
        raise InvalidValue("Файл не є резервною копією AquaStar")
    unknown = set(data["tables"]) - set(TABLE_ORDER)
    if unknown:
        raise InvalidValue(f"Невідомі таблиці в копії: {', '.join(sorted(unknown))}")
    return data


def save_upload(db: Session, raw: bytes, filename: str | None, now: datetime, user_id: int) -> dict:
    """Імпорт копії з файла: перевіряє вміст і зберігає в папку копій (відновлення — окремою дією)."""
    load(raw)
    name = filename if filename and NAME_RE.match(filename) and ".." not in filename else None
    path = safe_path(name or f"aquastar-upload-{now:%Y%m%d-%H%M%S}.json.gz")
    path.write_bytes(raw)
    audit(db, user_id, "backup.upload", {"name": path.name})
    db.commit()
    return info(path)


def restore(db: Session, name: str, user_id: int) -> dict:
    """Відновлює всю систему з копії однією транзакцією.

    TRUNCATE … RESTART IDENTITY CASCADE → вставка в порядку зовнішніх ключів → setval послідовностей.
    Якщо щось піде не так, транзакція відкочується і дані лишаються як були.
    """
    data = load(existing_path(name).read_bytes())
    tables = [Base.metadata.tables[n] for n in TABLE_ORDER]
    db.execute(text("TRUNCATE " + ", ".join(t.name for t in tables) + " RESTART IDENTITY CASCADE"))
    counts = {}
    for table in tables:
        rows = data["tables"].get(table.name, [])
        if rows:
            values = [{c.name: _db_value(c, row.get(c.name)) for c in table.columns if c.name in row} for row in rows]
            db.execute(table.insert(), values)
        counts[table.name] = len(rows)
        if "id" in table.columns:
            db.execute(
                text(f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM {table.name}")
            )
    # Адміністратора, що відновлює, у копії може не бути — тоді запис без user_id
    actor = user_id if db.get(User, user_id) is not None else None
    audit(db, actor, "backup.restore", {"name": name, "rows": sum(counts.values())})
    db.commit()
    return {"name": name, "restored_rows": counts}


def delete(db: Session, name: str, user_id: int) -> None:
    """Видаляє файл копії."""
    existing_path(name).unlink()
    audit(db, user_id, "backup.delete", {"name": name})
    db.commit()
