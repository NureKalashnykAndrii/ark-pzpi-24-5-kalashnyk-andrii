"""Збереження завантажених фото у папку media/."""
import secrets

from fastapi import HTTPException, UploadFile, status

from app.config import settings

ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}


async def save_photo(file: UploadFile, folder: str, prefix: str) -> str:
    """Перевіряє тип (jpeg/png) і розмір (≤ 5 МБ), зберігає файл. Повертає шлях відносно /media/."""
    extension = ALLOWED_TYPES.get(file.content_type or "")
    if extension is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Дозволені лише JPEG або PNG")
    content = await file.read(settings.max_photo_bytes + 1)
    if len(content) > settings.max_photo_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Фото більше 5 МБ")
    target_dir = settings.media_path / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{secrets.token_hex(4)}{extension}"
    (target_dir / filename).write_bytes(content)
    return f"{folder}/{filename}"
