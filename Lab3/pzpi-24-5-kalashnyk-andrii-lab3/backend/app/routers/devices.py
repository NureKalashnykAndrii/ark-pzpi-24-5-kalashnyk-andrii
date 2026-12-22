"""Вимірювальні вузли та їх калібрування."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import aquariums as aquariums_crud
from app.crud import calibrations as calibrations_crud
from app.crud import devices as devices_crud
from app.database import get_db
from app.deps import Pagination, get_current_user, not_found, pagination
from app.models import Device, User
from app.schemas.calibration import CalibrationCreate, CalibrationDue, CalibrationOut
from app.schemas.device import DeviceCreate, DeviceCreated, DeviceOut, DeviceUpdate, LatestReading
from app.services import calibrations as calibrations_service
from app.services import settings as settings_service

router = APIRouter(tags=["Вузли та калібрування"])


def get_device_or_404(db: Session, device_id: int, user: User) -> Device:
    """Свій вузол або 404."""
    device = devices_crud.get_owned(db, device_id, user.id)
    if device is None:
        raise not_found("Вузол")
    return device


@router.get("/devices", response_model=list[DeviceOut], summary="Список вузлів")
def list_devices(page: Pagination = Depends(pagination), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає вузли на акваріумах користувача."""
    return devices_crud.list_for_owner(db, user.id, page.limit, page.offset)


@router.post(
    "/devices",
    response_model=DeviceCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Створити вузол",
    description="Прив'язує вузол до вашого акваріума. У відповіді є `api_key` — **показується лише один раз**, "
    "у БД зберігається тільки його SHA-256. Якщо `interval_s` не вказано — береться системний параметр "
    "`default_interval_s`. Якщо в акваріума вже є вузол — 409.",
    responses={409: {"description": "В акваріума вже є вузол"}},
)
def create_device(data: DeviceCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Створює вузол і повертає його ключ."""
    if aquariums_crud.get_owned(db, data.aquarium_id, user.id) is None:
        raise not_found("Акваріум")
    try:
        device, api_key = devices_crud.create(db, data, settings_service.get_int(db, "default_interval_s"))
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="В акваріума вже є вузол") from exc
    return DeviceCreated(**DeviceOut.model_validate(device).model_dump(), api_key=api_key)


@router.get("/devices/{device_id}", response_model=DeviceOut, summary="Один вузол")
def get_device(device_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає свій вузол."""
    return get_device_or_404(db, device_id, user)


@router.put(
    "/devices/{device_id}",
    response_model=DeviceOut,
    summary="Змінити вузол",
    description="Змінює `name`, `interval_s` (10–3600 с) і `is_active`. Неактивний вузол не може надсилати дані.",
)
def update_device(device_id: int, data: DeviceUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Оновлює свій вузол."""
    return devices_crud.update(db, get_device_or_404(db, device_id, user), data)


@router.delete(
    "/devices/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити вузол",
    description="Історія показань лишається за акваріумом.",
)
def delete_device(device_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє свій вузол."""
    devices_crud.delete(db, get_device_or_404(db, device_id, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/devices/{device_id}/latest",
    response_model=list[LatestReading],
    summary="Останні показання вузла",
    description="Останні `value` і `raw_value` за кожним параметром — для калібрування та перевірки датчиків.",
)
def latest(device_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає останнє показання за кожним параметром."""
    get_device_or_404(db, device_id, user)
    return devices_crud.latest_readings(db, device_id)


@router.get("/devices/{device_id}/calibrations", response_model=list[CalibrationOut], summary="Історія калібрувань")
def list_calibrations(
    device_id: int,
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає калібрування вузла, найновіші спочатку."""
    get_device_or_404(db, device_id, user)
    items = calibrations_crud.list_for_device(db, device_id, page.limit, page.offset)
    return [calibrations_crud.to_dict(db, c) for c in items]


@router.post(
    "/devices/{device_id}/calibrations",
    response_model=CalibrationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Нове калібрування",
    description="Одна точка (`ref1`, `raw1`): `slope = 1`, `offset = ref1 − raw1`. "
    "Дві точки: `slope = (ref2 − ref1) / (raw2 − raw1)`, `offset = ref1 − slope·raw1`. "
    "Відповідь містить обчислені `slope`, `offset` і `next_due_at`.",
)
def create_calibration(
    device_id: int, data: CalibrationCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Зберігає калібрування свого вузла."""
    get_device_or_404(db, device_id, user)
    return calibrations_crud.to_dict(db, calibrations_crud.create(db, device_id, data))


@router.get(
    "/calibrations/due",
    response_model=list[CalibrationDue],
    summary="Нагадування про калібрування",
    description="Для кожного вашого вузла: остання дата калібрування pH і температури, `next_due_at` "
    "(= дата + `calibration_interval_days`) і `overdue`. pH без жодного калібрування теж у списку (`overdue = true`).",
)
def calibrations_due(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає стан калібрувань датчиків користувача."""
    return calibrations_service.due_list(db, user, datetime.now(timezone.utc))


@router.delete("/calibrations/{calibration_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Видалити калібрування")
def delete_calibration(calibration_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє калібрування свого вузла."""
    cal = calibrations_crud.get_owned(db, calibration_id, user.id)
    if cal is None:
        raise not_found("Калібрування")
    calibrations_crud.delete(db, cal)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
