"""Власний профіль користувача, видалення акаунта і копія своїх даних."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.crud import users as users_crud
from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas.user import UserOut, UserUpdate
from app.services import user_data
from app.services.audit import audit

router = APIRouter(prefix="/users", tags=["Користувачі"])


@router.get("/me", response_model=UserOut, summary="Мій профіль", description="Дані поточного користувача.")
def read_me(user: User = Depends(get_current_user)):
    """Повертає профіль користувача з токена."""
    return user


@router.put(
    "/me",
    response_model=UserOut,
    summary="Змінити профіль",
    description="Змінює `full_name`, `locale` (uk/en), `unit_system` (metric/imperial), `timezone`. "
    "Для зміни пароля передайте `current_password` і `new_password`; невірний поточний пароль — 400.",
    responses={400: {"description": "Невірний поточний пароль"}},
)
def update_me(data: UserUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Оновлює профіль поточного користувача."""
    try:
        users_crud.update(db, user, data)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    # у журнал — лише назви змінених полів, без значень і паролів
    changed = sorted(k for k in data.model_dump(exclude_unset=True) if k != "current_password")
    audit(db, user.id, "user.update", {"fields": changed})
    db.commit()
    return user


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити акаунт",
    description="Видаляє акаунт разом з усіма профілями, акваріумами, вузлами й показаннями (право на забуття, GDPR).",
)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє поточного користувача і всі його дані."""
    # Запис лишиться в журналі з user_id = NULL (ON DELETE SET NULL) — без персональних даних
    audit(db, user.id, "user.delete", {"user_id": user.id})
    users_crud.delete(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/me/export",
    summary="Копія моїх даних",
    description="JSON з усіма даними користувача: профіль, профілі меж, акваріуми, вузли, калібрування, показання, "
    "події, агрегати, журнал обслуговування і власні записи журналу аудиту (право на доступ до даних, GDPR). "
    "Хеші пароля і ключів пристроїв не віддаються.",
)
def export_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає копію всіх даних поточного користувача."""
    return user_data.export_user(db, user, datetime.now(timezone.utc))
