"""Журнал аудиту: запис дій користувачів, адміністраторів і системи в таблицю audit_log."""
import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(db: Session, user_id: int | None, action: str, details: Any = None) -> AuditLog:
    """Додає запис до журналу в поточній транзакції (commit робить той, хто викликав).

    details - рядок або словник (зберігається як JSON). user_id = None - дія системи.
    """
    if details is not None and not isinstance(details, str):
        details = json.dumps(details, ensure_ascii=False, default=str)
    entry = AuditLog(user_id=user_id, action=action, details=details)
    db.add(entry)
    return entry
