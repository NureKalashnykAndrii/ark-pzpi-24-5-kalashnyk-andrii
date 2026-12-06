"""Протокол вимірювального вузла ESP32 (автентифікація заголовком X-Device-Key)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.crud import calibrations as calibrations_crud
from app.crud import measurements as measurements_crud
from app.database import get_db
from app.deps import get_current_device
from app.models import Device
from app.schemas.measurement import BatchResult, Coefficients, DeviceConfig, LimitsOut, MeasurementBatch

router = APIRouter(prefix="/device", tags=["Протокол пристрою"])

UNAUTHORIZED = {401: {"description": "Невірний ключ або вузол неактивний"}}


@router.post(
    "/measurements",
    response_model=BatchResult,
    summary="Надіслати пакет показань",
    description="Приймає до 500 показань. Повторно надіслані показання (той самий вузол, параметр і час) "
    "не дублюються — вони рахуються в `duplicates`. Сервер оновлює `last_seen_at` і `firmware_version`.",
    responses=UNAUTHORIZED,
)
def post_measurements(batch: MeasurementBatch, device: Device = Depends(get_current_device), db: Session = Depends(get_db)):
    """Зберігає пакет показань від вузла."""
    accepted, duplicates = measurements_crud.save_batch(db, device, batch)
    return BatchResult(accepted=accepted, duplicates=duplicates)


@router.get(
    "/config",
    response_model=DeviceConfig,
    summary="Конфігурація вузла",
    description="Період вимірювань, межі профілю акваріума (або `null`), коефіцієнти останнього "
    "калібрування для `ph` і `temperature` (або `null`) та час сервера.",
    responses=UNAUTHORIZED,
)
def get_config(device: Device = Depends(get_current_device), db: Session = Depends(get_db)):
    """Повертає налаштування, які ESP32 застосовує під час вимірювань."""
    profile = device.aquarium.profile
    calibrations: dict[str, Coefficients | None] = {}
    for metric in ("ph", "temperature"):
        cal = calibrations_crud.latest_for_device(db, device.id, metric)
        if cal is None:
            calibrations[metric] = None
        else:
            slope, offset = calibrations_crud.coefficients(cal)
            calibrations[metric] = Coefficients(slope=round(slope, 6), offset=round(offset, 6), performed_at=cal.performed_at)
    return DeviceConfig(
        device_id=device.id,
        aquarium_id=device.aquarium_id,
        interval_s=device.interval_s,
        limits=LimitsOut.model_validate(profile) if profile else None,
        calibrations=calibrations,
        server_time=datetime.now(timezone.utc),
    )
