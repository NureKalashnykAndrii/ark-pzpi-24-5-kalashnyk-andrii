"""Точка входу сервера AquaStar: створення FastAPI, підключення роутерів, CORS, обробка помилок,
роздача фото і запуск планувальника фонових задач."""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import SessionLocal
from app.routers import admin, auth, aquariums, device_api, devices, events, health, maintenance, profiles, users
from app.services import scheduler
from app.services.audit import audit
from app.services.errors import ServiceError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("aquastar")

DESCRIPTION = """
REST API системи моніторингу акваріумів **AquaStar**.

* Користувачі автентифікуються JWT-токеном: `POST /api/auth/login`, потім кнопка **Authorize**.
* Вимірювальні вузли ESP32 — заголовком `X-Device-Key`.
* Адміністративні функції — `/api/admin/*`, лише для ролі `admin` (іншим — **403**).
* Чужі ресурси повертають **404**. Помилки — у форматі `{"detail": ...}`.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Під час роботи сервера у фоні працює планувальник (якщо SCHEDULER_ENABLED)."""
    task = asyncio.create_task(scheduler.run_forever()) if settings.scheduler_enabled else None
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="AquaStar API", version="1.0.0", description=DESCRIPTION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_utf8_charset(request, call_next):
    """Додає charset=utf-8 до JSON-відповідей, щоб українські тексти коректно читали всі клієнти (зокрема PowerShell 5.1)."""
    response = await call_next(request)
    if response.headers.get("content-type") == "application/json":
        response.headers["content-type"] = "application/json; charset=utf-8"
    return response


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError):
    """Помилки бізнес-логіки (404/409/422) → JSON {"detail": ...}."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    """Будь-яка непередбачена помилка: 500 без технічних подробиць для клієнта, запис error у журнал аудиту."""
    logger.error("Необроблена помилка %s %s: %s", request.method, request.url.path, exc.__class__.__name__)
    try:
        with SessionLocal() as db:
            audit(db, None, "error", {"method": request.method, "path": request.url.path, "error": exc.__class__.__name__})
            db.commit()
    except Exception:  # БД може бути недоступна - тоді лишається лише запис у лозі сервера
        logger.exception("Не вдалося записати помилку в журнал аудиту")
    return JSONResponse(status_code=500, content={"detail": "Внутрішня помилка сервера"})


for module in (health, auth, users, profiles, aquariums, devices, maintenance, events, device_api, admin):
    app.include_router(module.router, prefix="/api")

# Завантажені фото доступні за адресою /media/<шлях>
settings.media_path.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_path), name="media")
