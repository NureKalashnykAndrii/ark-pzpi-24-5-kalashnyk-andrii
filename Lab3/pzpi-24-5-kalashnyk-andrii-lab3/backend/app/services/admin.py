"""Адміністрування: користувачі, вузли, статистика системи, журнал аудиту."""
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Aquarium, AuditLog, Device, Event, Measurement, User
from app.security import generate_device_key, hash_device_key
from app.services import llm
from app.services.audit import audit
from app.services.errors import Conflict, NotFound


# ---------- Користувачі ----------

def list_users(db: Session, q: str | None, role: str | None, is_active: bool | None, limit: int, offset: int) -> list[User]:
    """Пошук за email або ім'ям (без урахування регістру), фільтри за роллю й активністю."""
    query = select(User)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.where(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if role:
        query = query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    return list(db.scalars(query.order_by(User.id).limit(limit).offset(offset)))


def update_user(db: Session, admin: User, user_id: int, role: str | None, is_active: bool | None) -> User:
    """Змінює роль або блокує/розблоковує користувача.

    Заблокувати себе чи зняти з себе права адміністратора не можна — інакше система може лишитися без адміна.
    """
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("Користувача не знайдено")
    if user.id == admin.id and (is_active is False or role == "user"):
        raise Conflict("Не можна заблокувати себе або зняти з себе роль адміністратора")
    changes = {}
    if role is not None and role != user.role:
        changes["role"] = [user.role, role]
        user.role = role
    if is_active is not None and is_active != user.is_active:
        changes["is_active"] = [user.is_active, is_active]
        user.is_active = is_active
    audit(db, admin.id, "admin.user_update", {"user_id": user.id, "changes": changes})
    db.commit()
    return user


# ---------- Вимірювальні вузли ----------

def is_online(device: Device, now: datetime) -> bool:
    """Вузол на зв'язку, якщо виходив на зв'язок не пізніше ніж 3 періоди вимірювань тому."""
    return device.last_seen_at is not None and now - device.last_seen_at <= timedelta(seconds=3 * device.interval_s)


def list_devices(db: Session, now: datetime, limit: int, offset: int) -> list[dict]:
    """Усі вузли системи з власником, акваріумом і станом зв'язку."""
    query = (
        select(Device)
        .options(selectinload(Device.aquarium).selectinload(Aquarium.owner))
        .order_by(Device.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        {
            "id": d.id,
            "name": d.name,
            "aquarium_id": d.aquarium_id,
            "aquarium_name": d.aquarium.name,
            "owner_id": d.aquarium.owner_id,
            "owner_email": d.aquarium.owner.email,
            "firmware_version": d.firmware_version,
            "interval_s": d.interval_s,
            "last_seen_at": d.last_seen_at,
            "is_active": d.is_active,
            "online": is_online(d, now),
        }
        for d in db.scalars(query)
    ]


def _device(db: Session, device_id: int) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise NotFound("Вузол не знайдено")
    return device


def revoke_device(db: Session, admin: User, device_id: int) -> Device:
    """Відкликає ключ: вузол стає неактивним і отримує 401 на будь-який запит."""
    device = _device(db, device_id)
    device.is_active = False
    audit(db, admin.id, "admin.device_revoke", {"device_id": device.id})
    db.commit()
    return device


def rotate_device_key(db: Session, admin: User, device_id: int) -> tuple[Device, str]:
    """Видає новий ключ (старий одразу перестає діяти) і активує вузол. Ключ показується один раз."""
    device = _device(db, device_id)
    api_key = generate_device_key()
    device.api_key_hash = hash_device_key(api_key)
    device.is_active = True
    audit(db, admin.id, "admin.device_rotate_key", {"device_id": device.id})
    db.commit()
    return device, api_key


# ---------- Журнал і статистика ----------

def list_audit(
    db: Session, action: str | None, user_id: int | None, date_from: datetime | None, date_to: datetime | None,
    limit: int, offset: int,
) -> list[dict]:
    """Записи журналу аудиту, найновіші спочатку. action — префікс (напр. «auth.» або «admin.»)."""
    query = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.user_id)
    if action:
        query = query.where(AuditLog.action.startswith(action, autoescape=True))
    if user_id is not None:
        query = query.where(AuditLog.user_id == user_id)
    if date_from:
        query = query.where(AuditLog.created_at >= date_from)
    if date_to:
        query = query.where(AuditLog.created_at <= date_to)
    query = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset)
    return [
        {"id": e.id, "user_id": e.user_id, "user_email": email, "action": e.action, "details": e.details, "created_at": e.created_at}
        for e, email in db.execute(query)
    ]


def stats(db: Session, now: datetime) -> dict:
    """Зведення стану системи для адміністратора."""
    devices = list(db.scalars(select(Device)))
    online = sum(1 for d in devices if d.is_active and is_online(d, now))
    open_events = dict(
        db.execute(select(Event.type, func.count()).where(Event.resolved_at.is_(None)).group_by(Event.type)).all()
    )
    return {
        "users_total": db.scalar(select(func.count()).select_from(User)),
        "users_active": db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))),
        "aquariums": db.scalar(select(func.count()).select_from(Aquarium)),
        "devices_total": len(devices),
        "devices_online": online,
        "devices_offline": len(devices) - online,
        "open_events": {t: open_events.get(t, 0) for t in ("out_of_range", "leak", "sensor_fault")},
        "measurements_24h": db.scalar(
            select(func.count()).select_from(Measurement).where(Measurement.received_at >= now - timedelta(hours=24))
        ),
        "llm_calls_today": llm.model_calls_today(db, now),
        "server_time": now,
    }
