"""Адміністративне API: користувачі, вузли, системні параметри, журнал, статистика,
резервні копії, експорт, сертифікат TLS і ручний запуск фонових задач. Лише для role=admin."""
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import Pagination, pagination, require_admin
from app.models import User
from app.schemas.admin import (
    AdminDeviceOut,
    AdminUserUpdate,
    AuditOut,
    BackupCreated,
    BackupOut,
    JobResult,
    RestoreOut,
    RotatedKey,
    SettingIn,
    SettingOut,
    StatsOut,
    TlsOut,
)
from app.schemas.device import DeviceOut
from app.schemas.user import UserOut
from app.services import admin as admin_service
from app.services import backup as backup_service
from app.services import export as export_service
from app.services import settings as settings_service
from app.services import tls as tls_service
from app.services.audit import audit
from app.services.errors import NotFound
from app.services.scheduler import JOBS

router = APIRouter(
    prefix="/admin",
    tags=["Адміністрування"],
    dependencies=[Depends(require_admin)],
    responses={403: {"description": "Потрібні права адміністратора"}},
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Користувачі ----------

@router.get("/users", response_model=list[UserOut], summary="Користувачі", description="Пошук `q` за email або ім'ям, фільтри `role` і `is_active`, пагінація.")
def list_users(
    q: str | None = Query(None, description="Частина email або імені"),
    role: Literal["user", "admin"] | None = None,
    is_active: bool | None = None,
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
):
    """Повертає користувачів системи."""
    return admin_service.list_users(db, q, role, is_active, page.limit, page.offset)


@router.patch(
    "/users/{user_id}",
    response_model=UserOut,
    summary="Змінити роль / заблокувати",
    description="`is_active: false` — блокування (вхід неможливий, чинний токен перестає діяти). "
    "Заблокувати себе чи зняти з себе роль admin — 409.",
    responses={404: {"description": "Користувача не знайдено"}, 409: {"description": "Дія над власним акаунтом"}},
)
def update_user(user_id: int, data: AdminUserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Змінює роль або активність користувача."""
    return admin_service.update_user(db, admin, user_id, data.role, data.is_active)


# ---------- Вузли ----------

@router.get("/devices", response_model=list[AdminDeviceOut], summary="Усі вузли", description="Власник, акваріум, `last_seen_at`, прошивка і `online` (зв'язок не пізніше 3 × interval_s).")
def list_devices(page: Pagination = Depends(pagination), db: Session = Depends(get_db)):
    """Повертає всі вузли системи."""
    return admin_service.list_devices(db, _now(), page.limit, page.offset)


@router.post("/devices/{device_id}/revoke", response_model=DeviceOut, summary="Відкликати ключ вузла", description="Вузол стає неактивним: його запити отримують 401.")
def revoke_device(device_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Відкликає ключ вузла."""
    return admin_service.revoke_device(db, admin, device_id)


@router.post("/devices/{device_id}/rotate-key", response_model=RotatedKey, summary="Новий ключ вузла", description="Старий ключ одразу перестає діяти, вузол активується. Новий `api_key` показується **лише один раз**.")
def rotate_key(device_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Видає вузлу новий ключ."""
    device, api_key = admin_service.rotate_device_key(db, admin, device_id)
    return RotatedKey(**DeviceOut.model_validate(device).model_dump(), api_key=api_key)


# ---------- Системні параметри ----------

@router.get("/settings", response_model=list[SettingOut], summary="Системні параметри", description="Значення, межі, опис і хто/коли змінював.")
def list_settings(db: Session = Depends(get_db)):
    """Повертає всі системні параметри."""
    return settings_service.list_all(db)


@router.put(
    "/settings/{key}",
    response_model=SettingOut,
    summary="Змінити параметр",
    description="Невідомий ключ — 404, значення поза межами — 422.",
    responses={404: {"description": "Невідомий параметр"}, 422: {"description": "Значення поза межами"}},
)
def update_setting(key: str, data: SettingIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Змінює системний параметр."""
    settings_service.set_value(db, key, data.value, admin.id)
    audit(db, admin.id, "settings.update", {"key": key, "value": data.value})
    db.commit()
    return next(s for s in settings_service.list_all(db) if s["key"] == key)


# ---------- Журнал і статистика ----------

@router.get("/audit-log", response_model=list[AuditOut], summary="Журнал аудиту", description="Найновіші спочатку. `action` — префікс (`auth.`, `admin.`, `event.` …), `user_id`, проміжок `from`–`to`.")
def audit_log(
    action: str | None = Query(None, description="Префікс дії"),
    user_id: int | None = None,
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    page: Pagination = Depends(pagination),
    db: Session = Depends(get_db),
):
    """Повертає записи журналу аудиту."""
    return admin_service.list_audit(db, action, user_id, date_from, date_to, page.limit, page.offset)


@router.get("/stats", response_model=StatsOut, summary="Статистика системи", description="Користувачі, акваріуми, вузли online/offline, відкриті події за типами, показання за 24 год, звернення до LLM сьогодні.")
def stats(db: Session = Depends(get_db)):
    """Повертає зведення стану системи."""
    return admin_service.stats(db, _now())


# ---------- Фонові задачі ----------

@router.post(
    "/jobs/{name}/run",
    response_model=JobResult,
    summary="Запустити фонову задачу зараз",
    description="`notify` — повтор сповіщень, `rollup` — агрегати, `llm` — підсумки, `retention` — очищення, `backup` — копія.",
    responses={404: {"description": "Невідома задача"}},
)
def run_job(name: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Виконує фонову задачу негайно."""
    job = JOBS.get(name)
    if job is None:
        raise NotFound(f"Задачу {name} не знайдено; доступні: {', '.join(JOBS)}")
    audit(db, admin.id, "job.run", {"job": name})
    db.commit()
    result = job.func(db, _now())
    return JobResult(job=name, result=json.loads(json.dumps(result, default=str)))


# ---------- Резервні копії ----------

@router.post("/backups", response_model=BackupCreated, status_code=status.HTTP_201_CREATED, summary="Створити резервну копію", description="JSON усіх таблиць у gzip; зберігаються останні `backup_keep` копій. Фото не входять.")
def create_backup(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Створює резервну копію зараз."""
    return backup_service.create(db, _now(), admin.id)


@router.get("/backups", response_model=list[BackupOut], summary="Список копій")
def list_backups():
    """Повертає файли копій, найновіші спочатку."""
    return backup_service.list_backups()


@router.post("/backups/upload", response_model=BackupOut, status_code=status.HTTP_201_CREATED, summary="Завантажити копію (імпорт)", description="`multipart/form-data`, поле `file` — файл `.json.gz`. Вміст перевіряється; відновлення — окремою дією.")
async def upload_backup(file: UploadFile = File(...), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Зберігає завантажену копію."""
    return backup_service.save_upload(db, await file.read(), file.filename, _now(), admin.id)


@router.get("/backups/{name}", summary="Завантажити файл копії", response_class=FileResponse, responses={404: {"description": "Копію не знайдено"}})
def download_backup(name: str):
    """Віддає файл копії."""
    return FileResponse(backup_service.existing_path(name), media_type="application/gzip", filename=name)


@router.post(
    "/backups/{name}/restore",
    response_model=RestoreOut,
    summary="Відновити систему з копії",
    description="**Замінює всі дані** вмістом копії однією транзакцією (у разі помилки нічого не змінюється). "
    "Після відновлення варто увійти знову.",
)
def restore_backup(name: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Відновлює БД з копії."""
    return backup_service.restore(db, name, admin.id)


@router.delete("/backups/{name}", status_code=status.HTTP_204_NO_CONTENT, summary="Видалити копію")
def delete_backup(name: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Видаляє файл копії."""
    backup_service.delete(db, name, admin.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Експорт ----------

@router.get("/export", summary="Експорт таблиці", description="Таблиці: " + ", ".join(export_service.EXPORTABLE) + ". Формат `json` або `csv`.")
def export_table(
    table: Literal["aquariums", "limit_profiles", "measurements", "maintenance_records", "system_settings"],
    format: Literal["json", "csv"] = "json",
    db: Session = Depends(get_db),
):
    """Вивантажує таблицю у файл."""
    columns, rows = export_service.export_table(db, table)
    filename = f"{table}-{_now():%Y%m%d-%H%M%S}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if format == "csv":
        return Response(export_service.to_csv(columns, rows), media_type="text/csv; charset=utf-8", headers=headers)
    content = json.dumps(rows, ensure_ascii=False, indent=1)
    return Response(content, media_type="application/json; charset=utf-8", headers=headers)


# ---------- TLS ----------

@router.get("/tls", response_model=TlsOut, summary="Сертифікат TLS", description="Суб'єкт, видавець, строк дії, днів лишилося; `warning` — менше 30 днів. Немає файла — 404.")
def tls_info():
    """Повертає стан сертифіката сервера."""
    return tls_service.cert_info(_now())


@router.post(
    "/tls",
    response_model=TlsOut,
    summary="Замінити сертифікат TLS",
    description="`multipart/form-data`: `cert` (PEM) і `key` (PEM без пароля). Перевіряється, що вони утворюють пару "
    "і сертифікат не прострочений (інакше 422). Діє після перезапуску сервера.",
)
async def tls_upload(
    cert: UploadFile = File(...), key: UploadFile = File(...), admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    """Замінює сертифікат і ключ сервера."""
    return tls_service.replace(db, await cert.read(), await key.read(), admin.id, _now())
