"""Точка входу сервера AquaStar: створення FastAPI, підключення роутерів, CORS, роздача фото."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import auth, aquariums, device_api, devices, health, maintenance, profiles, users

DESCRIPTION = """
REST API системи моніторингу акваріумів **AquaStar**.

* Користувачі автентифікуються JWT-токеном: `POST /api/auth/login`, потім кнопка **Authorize**.
* Вимірювальні вузли ESP32 — заголовком `X-Device-Key`.
* Чужі ресурси повертають **404**. Помилки — у форматі `{"detail": ...}`.
"""

app = FastAPI(title="AquaStar API", version="0.2.0", description=DESCRIPTION)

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


for module in (health, auth, users, profiles, aquariums, devices, maintenance, device_api):
    app.include_router(module.router, prefix="/api")

# Завантажені фото доступні за адресою /media/<шлях>
settings.media_path.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_path), name="media")
