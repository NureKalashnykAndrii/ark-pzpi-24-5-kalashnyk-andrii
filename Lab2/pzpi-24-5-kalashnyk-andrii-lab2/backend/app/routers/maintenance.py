"""Окремі записи журналу обслуговування."""
from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.crud import maintenance as maintenance_crud
from app.database import get_db
from app.deps import get_current_user, not_found
from app.media import save_photo
from app.models import MaintenanceRecord, User
from app.schemas.maintenance import MaintenanceIn, MaintenanceOut

router = APIRouter(prefix="/maintenance", tags=["Журнал обслуговування"])


def _get_or_404(db: Session, record_id: int, user: User) -> MaintenanceRecord:
    """Свій запис журналу або 404."""
    record = maintenance_crud.get_owned(db, record_id, user.id)
    if record is None:
        raise not_found("Запис")
    return record


@router.get("/{record_id}", response_model=MaintenanceOut, summary="Один запис")
def get_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає свій запис журналу."""
    return _get_or_404(db, record_id, user)


@router.put("/{record_id}", response_model=MaintenanceOut, summary="Змінити запис", description="Повністю замінює тип, час і примітку.")
def update_record(record_id: int, data: MaintenanceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Оновлює свій запис журналу."""
    return maintenance_crud.update(db, _get_or_404(db, record_id, user), data)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Видалити запис")
def delete_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє свій запис журналу."""
    maintenance_crud.delete(db, _get_or_404(db, record_id, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{record_id}/photo",
    response_model=MaintenanceOut,
    summary="Фото до запису",
    description="`multipart/form-data`, поле `file`: JPEG або PNG до 5 МБ.",
)
async def upload_record_photo(
    record_id: int, file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Зберігає фото до запису журналу."""
    record = _get_or_404(db, record_id, user)
    path = await save_photo(file, "maintenance", str(record.id))
    return maintenance_crud.set_photo(db, record, path)
