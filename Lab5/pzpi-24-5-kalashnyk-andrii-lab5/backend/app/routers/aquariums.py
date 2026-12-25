"""Акваріуми, їхні фото, показання, агрегати, журнал обслуговування і події."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.crud import aquariums as aquariums_crud
from app.crud import events as events_crud
from app.crud import maintenance as maintenance_crud
from app.crud import measurements as measurements_crud
from app.crud import profiles as profiles_crud
from app.database import get_db
from app.deps import Pagination, get_current_user, not_found, pagination
from app.media import save_photo
from app.models import Aquarium, User
from app.schemas.aquarium import AquariumCreate, AquariumDetail, AquariumOut, AquariumOverview, AquariumUpdate
from app.schemas.event import EventOut
from app.schemas.maintenance import MaintenanceIn, MaintenanceOut
from app.schemas.measurement import AggregateOut, MeasurementOut
from app.services import aggregates as aggregates_service
from app.services import overview as overview_service

router = APIRouter(prefix="/aquariums", tags=["Акваріуми"])


def get_aquarium_or_404(db: Session, aquarium_id: int, user: User) -> Aquarium:
    """Свій акваріум або 404."""
    aquarium = aquariums_crud.get_owned(db, aquarium_id, user.id)
    if aquarium is None:
        raise not_found("Акваріум")
    return aquarium


def _check_profile(db: Session, profile_id: int | None, user: User) -> None:
    """Профіль, що призначається акваріуму, має належати тому ж користувачу."""
    if profile_id is not None and profiles_crud.get_owned(db, profile_id, user.id) is None:
        raise not_found("Профіль")


@router.get("", response_model=list[AquariumOut], summary="Список акваріумів")
def list_aquariums(page: Pagination = Depends(pagination), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає акваріуми поточного користувача."""
    return aquariums_crud.list_for_owner(db, user.id, page.limit, page.offset)


@router.post(
    "",
    response_model=AquariumOut,
    status_code=status.HTTP_201_CREATED,
    summary="Створити акваріум",
    description="`qr_token` генерує сервер. `profile_id` (необов'язковий) має бути вашим профілем, інакше 404.",
)
def create_aquarium(data: AquariumCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Створює акваріум."""
    _check_profile(db, data.profile_id, user)
    return aquariums_crud.create(db, user.id, data)


@router.get(
    "/overview",
    response_model=list[AquariumOverview],
    summary="Картки акваріумів",
    description="Усі акваріуми разом із межами, вузлом, останніми показаннями і станом. `state` за пріоритетом: "
    "`leak`, `fault`, `deviation` (за неусуненими подіями), `offline`, `no_device`, `normal`.",
)
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає дані для карток усіх акваріумів користувача."""
    return overview_service.build(db, user, datetime.now(timezone.utc))


@router.get(
    "/by-qr/{qr_token}",
    response_model=AquariumDetail,
    summary="Знайти акваріум за QR",
    description="Шукає серед ваших акваріумів той, чий `qr_token` закодовано в QR-коді.",
)
def get_by_qr(qr_token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає свій акваріум за токеном QR-коду."""
    aquarium = aquariums_crud.get_by_qr(db, qr_token, user.id)
    if aquarium is None:
        raise not_found("Акваріум")
    return aquarium


@router.get(
    "/{aquarium_id}",
    response_model=AquariumDetail,
    summary="Один акваріум",
    description="Акваріум разом із призначеним профілем меж і вимірювальним вузлом (або `null`).",
)
def get_aquarium(aquarium_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає свій акваріум з профілем і вузлом."""
    return get_aquarium_or_404(db, aquarium_id, user)


@router.put(
    "/{aquarium_id}",
    response_model=AquariumDetail,
    summary="Змінити акваріум",
    description="Змінює лише передані поля. `\"profile_id\": null` знімає профіль.",
)
def update_aquarium(
    aquarium_id: int, data: AquariumUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Оновлює свій акваріум."""
    aquarium = get_aquarium_or_404(db, aquarium_id, user)
    _check_profile(db, data.profile_id, user)
    aquariums_crud.update(db, aquarium, data)
    return get_aquarium_or_404(db, aquarium_id, user)


@router.delete(
    "/{aquarium_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити акваріум",
    description="Каскадно видаляє вузол, калібрування, показання, події та журнал обслуговування.",
)
def delete_aquarium(aquarium_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє свій акваріум."""
    aquariums_crud.delete(db, get_aquarium_or_404(db, aquarium_id, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{aquarium_id}/photo",
    response_model=AquariumOut,
    summary="Завантажити фото акваріума",
    description="`multipart/form-data`, поле `file`: JPEG або PNG до 5 МБ (інакше 415/413). "
    "Файл доступний за адресою `/media/<photo_path>`.",
)
async def upload_aquarium_photo(
    aquarium_id: int, file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Зберігає фото акваріума."""
    aquarium = get_aquarium_or_404(db, aquarium_id, user)
    path = await save_photo(file, "aquariums", str(aquarium.id))
    return aquariums_crud.set_photo(db, aquarium, path)


@router.get(
    "/{aquarium_id}/measurements",
    response_model=list[MeasurementOut],
    summary="Показання акваріума",
    description="Фільтри: `metric`, проміжок `from`–`to` (ISO 8601). Результат — за зростанням часу; "
    "якщо записів більше за `limit`, повертаються найновіші.",
)
def list_measurements(
    aquarium_id: int,
    metric: Literal["temperature", "ph", "level", "leak"] | None = Query(None, description="Параметр"),
    date_from: datetime | None = Query(None, alias="from", description="Від (включно)"),
    date_to: datetime | None = Query(None, alias="to", description="До (включно)"),
    limit: int = Query(500, ge=1, le=5000, description="Кількість записів (1–5000)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає показання свого акваріума."""
    get_aquarium_or_404(db, aquarium_id, user)
    return measurements_crud.list_for_aquarium(db, aquarium_id, metric, date_from, date_to, limit)


@router.get(
    "/{aquarium_id}/aggregates",
    response_model=list[AggregateOut],
    summary="Агрегати показань",
    description="Мінімум, максимум, середнє і кількість достовірних показань за годину (`period=hour`, UTC) "
    "або добу (`period=day`, за часовим поясом власника). За зростанням часу. Агрегати перераховуються щогодини "
    "за останні 48 год і зберігаються довше за сирі показання.",
)
def list_aggregates(
    aquarium_id: int,
    metric: Literal["temperature", "ph", "level", "leak"] = Query(..., description="Параметр"),
    period: Literal["hour", "day"] = Query("hour", description="Період"),
    date_from: datetime | None = Query(None, alias="from", description="Від (включно)"),
    date_to: datetime | None = Query(None, alias="to", description="До (включно)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає агрегати свого акваріума."""
    get_aquarium_or_404(db, aquarium_id, user)
    return aggregates_service.list_for_aquarium(db, aquarium_id, metric, period, date_from, date_to)


@router.get("/{aquarium_id}/maintenance", response_model=list[MaintenanceOut], summary="Журнал обслуговування")
def list_maintenance(
    aquarium_id: int,
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає записи журналу, найновіші спочатку."""
    get_aquarium_or_404(db, aquarium_id, user)
    return maintenance_crud.list_for_aquarium(db, aquarium_id, page.limit, page.offset)


@router.post(
    "/{aquarium_id}/maintenance",
    response_model=MaintenanceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Додати запис обслуговування",
    description="Тип: `water_change`, `filter_cleaning` або `other`; `performed_at` — з часовим поясом.",
)
def create_maintenance(
    aquarium_id: int, data: MaintenanceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Додає запис до журналу свого акваріума."""
    get_aquarium_or_404(db, aquarium_id, user)
    return maintenance_crud.create(db, aquarium_id, data)


@router.get(
    "/{aquarium_id}/events",
    response_model=list[EventOut],
    summary="Події акваріума",
    description="Події акваріума, найновіші спочатку. Фільтр `status`.",
)
def list_events(
    aquarium_id: int,
    status_filter: Literal["active", "acknowledged", "resolved"] | None = Query(None, alias="status"),
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає події свого акваріума."""
    get_aquarium_or_404(db, aquarium_id, user)
    return events_crud.list_for_aquarium(db, aquarium_id, status_filter, page.limit, page.offset)
