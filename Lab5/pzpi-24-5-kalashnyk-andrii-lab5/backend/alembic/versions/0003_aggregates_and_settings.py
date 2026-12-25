"""Таблиця measurement_aggregates і нові системні параметри бізнес-правил.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07 16:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Параметри, які мають бути в system_settings (існуючі значення не змінюються)
SETTINGS = {
    "default_interval_s": "60",
    "raw_retention_days": "90",
    "calibration_interval_days": "30",
    "llm_daily_limit": "50",
    "rule_consecutive": "3",
    "fault_consecutive": "3",
    "notify_repeat_min": "15",
    "comparison_window_h": "24",
    "backup_keep": "7",
}
NEW_KEYS = ("rule_consecutive", "fault_consecutive", "notify_repeat_min", "comparison_window_h", "backup_keep")


def upgrade() -> None:
    op.create_table(
        "measurement_aggregates",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("aquarium_id", sa.Integer(), nullable=False),
        sa.Column("metric", sa.String(length=12), nullable=False),
        sa.Column("period", sa.String(length=4), nullable=False),
        sa.Column("bucket_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("min_value", sa.Numeric(precision=8, scale=3), nullable=False),
        sa.Column("max_value", sa.Numeric(precision=8, scale=3), nullable=False),
        sa.Column("avg_value", sa.Numeric(precision=8, scale=3), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "metric IN ('temperature', 'ph', 'level', 'leak')", name=op.f("ck_measurement_aggregates_metric")
        ),
        sa.CheckConstraint("period IN ('hour', 'day')", name=op.f("ck_measurement_aggregates_period")),
        sa.ForeignKeyConstraint(
            ["aquarium_id"], ["aquariums.id"],
            name=op.f("fk_measurement_aggregates_aquarium_id_aquariums"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_measurement_aggregates")),
        sa.UniqueConstraint(
            "aquarium_id", "metric", "period", "bucket_start", name="uq_measurement_aggregates_bucket"
        ),
    )
    for key, value in SETTINGS.items():
        op.execute(
            sa.text("INSERT INTO system_settings (key, value) VALUES (:k, :v) ON CONFLICT (key) DO NOTHING")
            .bindparams(k=key, v=value)
        )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM system_settings WHERE key = ANY(:keys)").bindparams(keys=list(NEW_KEYS)))
    op.drop_table("measurement_aggregates")
