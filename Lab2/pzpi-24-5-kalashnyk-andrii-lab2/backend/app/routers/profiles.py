"""Профілі допустимих меж."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import profiles as profiles_crud
from app.database import get_db
from app.deps import Pagination, get_current_user, not_found, pagination
from app.models import LimitProfile, User
from app.schemas.profile import ProfileIn, ProfileOut

router = APIRouter(prefix="/profiles", tags=["Профілі меж"])

CONFLICT = {409: {"description": "Профіль із такою назвою вже існує"}}


def _get_or_404(db: Session, profile_id: int, user: User) -> LimitProfile:
    """Свій профіль або 404."""
    profile = profiles_crud.get_owned(db, profile_id, user.id)
    if profile is None:
        raise not_found("Профіль")
    return profile


def _save(action):
    """Виконує збереження і перетворює порушення унікальності назви на 409."""
    def wrapper(db: Session, *args):
        try:
            return action(db, *args)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Профіль із такою назвою вже існує") from exc
    return wrapper


@router.get("", response_model=list[ProfileOut], summary="Список профілів", description="Профілі меж поточного користувача.")
def list_profiles(page: Pagination = Depends(pagination), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає профілі користувача."""
    return profiles_crud.list_for_owner(db, user.id, page.limit, page.offset)


@router.post(
    "",
    response_model=ProfileOut,
    status_code=status.HTTP_201_CREATED,
    summary="Створити профіль",
    description="Межі: `temp_min < temp_max`, `0 ≤ ph_min < ph_max ≤ 14`, `0 ≤ level_min < level_max ≤ 100` "
    "(інакше 422). Назва унікальна в межах користувача (інакше 409).",
    responses=CONFLICT,
)
def create_profile(data: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Створює профіль меж."""
    return _save(profiles_crud.create)(db, user.id, data)


@router.get("/{profile_id}", response_model=ProfileOut, summary="Один профіль")
def get_profile(profile_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Повертає свій профіль за id."""
    return _get_or_404(db, profile_id, user)


@router.put(
    "/{profile_id}",
    response_model=ProfileOut,
    summary="Змінити профіль",
    description="Повністю замінює поля профілю (ті самі правила, що й при створенні).",
    responses=CONFLICT,
)
def update_profile(profile_id: int, data: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Оновлює свій профіль."""
    profile = _get_or_404(db, profile_id, user)
    return _save(profiles_crud.update)(db, profile, data)


@router.delete(
    "/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити профіль",
    description="Акваріуми з цим профілем лишаються без профілю (`profile_id = null`).",
)
def delete_profile(profile_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Видаляє свій профіль."""
    profiles_crud.delete(db, _get_or_404(db, profile_id, user))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
