"""Реєстрація і вхід користувачів."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.crud import users as users_crud
from app.database import get_db
from app.schemas.user import Token, UserOut, UserRegister
from app.security import create_access_token

router = APIRouter(prefix="/auth", tags=["Автентифікація"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Реєстрація",
    description="Створює обліковий запис. Пароль — щонайменше 8 символів, `consent` має бути `true`. "
    "Email зберігається в нижньому регістрі. Якщо email зайнятий — 409.",
    responses={409: {"description": "Email уже зареєстровано"}},
)
def register(data: UserRegister, db: Session = Depends(get_db)):
    """Реєструє нового користувача з роллю user."""
    if users_crud.get_by_email(db, data.email):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Email уже зареєстровано")
    return users_crud.create(db, data)


@router.post(
    "/login",
    response_model=Token,
    summary="Вхід",
    description="Форма OAuth2 (`application/x-www-form-urlencoded`): `username` = email, `password`. "
    "Повертає JWT на 24 години. Невірні дані — 401.",
    responses={401: {"description": "Невірний email або пароль"}},
)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Перевіряє email і пароль та видає токен доступу."""
    user = users_crud.authenticate(db, form.username, form.password)
    if user is None or not user.is_active:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Невірний email або пароль", headers={"WWW-Authenticate": "Bearer"}
        )
    return Token(access_token=create_access_token(user.id))
