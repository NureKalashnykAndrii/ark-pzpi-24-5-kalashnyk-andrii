"""Події всіх акваріумів користувача, їх підтвердження та усунення."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.crud import events as events_crud
from app.database import get_db
from app.deps import Pagination, get_current_user, pagination
from app.models import User
from app.schemas.event import EventOut, UserEventOut
from app.services import events as events_service

router = APIRouter(prefix="/events", tags=["Події"])

ERRORS = {404: {"description": "Подію не знайдено"}, 409: {"description": "Дія неможлива в поточному стані"}}


@router.get(
    "",
    response_model=list[UserEventOut],
    summary="Події всіх акваріумів",
    description="Події всіх ваших акваріумів, найновіші спочатку. Фільтр `status`.",
)
def list_events(
    status_filter: Literal["active", "acknowledged", "resolved"] | None = Query(None, alias="status"),
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає події поточного користувача."""
    return events_crud.list_for_owner(db, user.id, status_filter, page.limit, page.offset)


@router.post(
    "/{event_id}/acknowledge",
    response_model=EventOut,
    summary="Підтвердити подію",
    description="«Я бачу проблему»: повтор сповіщень припиняється. Вже підтверджена або усунена подія — 409.",
    responses=ERRORS,
)
def acknowledge(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Підтверджує свою подію."""
    event = events_service.get_owned(db, event_id, user)
    events_service.acknowledge(db, event, user, datetime.now(timezone.utc))
    return events_crud.to_dict(event)


@router.post(
    "/{event_id}/resolve",
    response_model=EventOut,
    summary="Усунути подію",
    description="Можливо лише коли параметр повернувся в норму: out_of_range — останнє достовірне показання в межах "
    "профілю; leak — останнє значення 0; sensor_fault — останнє показання не `invalid`. Інакше 409 з поясненням. "
    "Підтверджувати перед усуненням не обов'язково.",
    responses=ERRORS,
)
def resolve(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Позначає свою подію усуненою."""
    event = events_service.get_owned(db, event_id, user)
    events_service.resolve(db, event, user, datetime.now(timezone.utc))
    return events_crud.to_dict(event)
