"""Власний профіль користувача."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.crud import users as users_crud
from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas.user import UserOut, UserUpdate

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
        return users_crud.update(db, user, data)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити акаунт",
    description="Видаляє акаунт разом з усіма профілями, акваріумами, вузлами й показаннями (право на забуття, GDPR).",
)
def delete_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє поточного користувача і всі його дані."""
    users_crud.delete(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
