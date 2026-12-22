"""CRUD для калібрувань і обчислення коефіцієнтів."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud import settings as settings_crud
from app.models import Aquarium, Calibration, Device
from app.schemas.calibration import CalibrationCreate

DEFAULT_CALIBRATION_INTERVAL_DAYS = 30


def coefficients(cal: Calibration) -> tuple[float, float]:
    """Обчислює (slope, offset). Дві точки — лінійна функція; одна точка — лише зсув (slope = 1)."""
    ref1, raw1 = float(cal.ref1), float(cal.raw1)
    if cal.ref2 is None or cal.raw2 is None:
        return 1.0, ref1 - raw1
    slope = (float(cal.ref2) - ref1) / (float(cal.raw2) - raw1)
    return slope, ref1 - slope * raw1


def to_dict(db: Session, cal: Calibration) -> dict:
    """Калібрування разом з обчисленими slope, offset і датою наступного калібрування."""
    slope, offset = coefficients(cal)
    days = settings_crud.get_int(db, "calibration_interval_days", DEFAULT_CALIBRATION_INTERVAL_DAYS)
    return {
        "id": cal.id,
        "device_id": cal.device_id,
        "metric": cal.metric,
        "ref1": cal.ref1,
        "raw1": cal.raw1,
        "ref2": cal.ref2,
        "raw2": cal.raw2,
        "performed_at": cal.performed_at,
        "slope": round(slope, 6),
        "offset": round(offset, 6),
        "next_due_at": cal.performed_at + timedelta(days=days),
    }


def list_for_device(db: Session, device_id: int, limit: int, offset: int) -> list[Calibration]:
    """Історія калібрувань вузла, найновіші спочатку."""
    query = select(Calibration).where(Calibration.device_id == device_id).order_by(Calibration.performed_at.desc())
    return list(db.scalars(query.limit(limit).offset(offset)))


def latest_for_device(db: Session, device_id: int, metric: str) -> Calibration | None:
    """Останнє калібрування вузла для одного параметра."""
    query = (
        select(Calibration)
        .where(Calibration.device_id == device_id, Calibration.metric == metric)
        .order_by(Calibration.performed_at.desc(), Calibration.id.desc())
        .limit(1)
    )
    return db.scalar(query)


def get_owned(db: Session, calibration_id: int, owner_id: int) -> Calibration | None:
    """Калібрування за id, лише якщо вузол стоїть на акваріумі користувача."""
    query = (
        select(Calibration)
        .join(Calibration.device)
        .join(Device.aquarium)
        .where(Calibration.id == calibration_id, Aquarium.owner_id == owner_id)
    )
    return db.scalar(query)


def create(db: Session, device_id: int, data: CalibrationCreate) -> Calibration:
    """Зберігає калібрування; якщо час не вказано, його ставить БД (now())."""
    values = data.model_dump(exclude_none=True)
    cal = Calibration(device_id=device_id, **values)
    db.add(cal)
    db.commit()
    db.refresh(cal)
    return cal


def delete(db: Session, cal: Calibration) -> None:
    """Видаляє калібрування."""
    db.delete(cal)
    db.commit()
