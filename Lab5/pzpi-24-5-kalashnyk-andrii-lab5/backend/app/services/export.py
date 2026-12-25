"""Експорт таблиці у JSON або CSV (для адміністратора)."""
import csv
import io

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base
from app.services.backup import json_value

# Таблиці без паролів і ключів, які дозволено вивантажувати
EXPORTABLE = ("aquariums", "limit_profiles", "measurements", "maintenance_records", "system_settings")


def export_table(db: Session, table_name: str) -> tuple[list[str], list[dict]]:
    """Повертає (назви стовпців, рядки) таблиці, впорядковані за первинним ключем."""
    table = Base.metadata.tables[table_name]
    rows = db.execute(select(table).order_by(*table.primary_key.columns)).mappings()
    columns = [c.name for c in table.columns]
    return columns, [{k: json_value(v) for k, v in row.items()} for row in rows]


def to_csv(columns: list[str], rows: list[dict]) -> str:
    """CSV з BOM (щоб Excel правильно показав кирилицю) і роздільником «,»."""
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
