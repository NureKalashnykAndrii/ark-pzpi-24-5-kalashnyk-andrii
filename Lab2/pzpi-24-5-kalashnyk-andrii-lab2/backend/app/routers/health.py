"""Перевірка роботи сервера."""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import HealthOut

router = APIRouter(tags=["Службове"])


@router.get(
    "/health",
    response_model=HealthOut,
    summary="Стан сервера",
    description="Перевіряє, що сервер працює і БД відповідає на запит `SELECT 1`. Якщо БД недоступна — 503.",
    responses={503: {"description": "БД недоступна"}},
)
def health(db: Session = Depends(get_db)):
    """Повертає стан сервера і зв'язку з БД."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "error", "database": "unavailable"})
    return HealthOut(status="ok", database="ok")
