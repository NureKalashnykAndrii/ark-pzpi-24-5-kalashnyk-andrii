"""Видалення events.status: статус події обчислюється з acknowledged_at і resolved_at (3НФ).

Revision ID: 0002
Revises: 0001
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Разом зі стовпцем PostgreSQL видаляє і його CHECK-обмеження
    op.drop_column("events", "status")


def downgrade() -> None:
    op.add_column(
        "events",
        sa.Column("status", sa.String(length=12), server_default="active", nullable=False),
    )
    # Відновлюємо значення з дат, щоб відкат не втратив стан подій
    op.execute(
        "UPDATE events SET status = CASE WHEN resolved_at IS NOT NULL THEN 'resolved' "
        "WHEN acknowledged_at IS NOT NULL THEN 'acknowledged' ELSE 'active' END"
    )
    op.create_check_constraint(
        op.f("ck_events_status"), "events", "status IN ('active', 'acknowledged', 'resolved')"
    )
