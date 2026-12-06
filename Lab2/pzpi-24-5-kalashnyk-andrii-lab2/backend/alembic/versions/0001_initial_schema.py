"""Початкова схема БД AquaStar: 10 таблиць і початкові системні параметри.

Revision ID: 0001
Revises: 
Create Date: 2026-12-05 00:26:11.576104
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('full_name', sa.String(length=100), nullable=False),
    sa.Column('role', sa.String(length=10), server_default='user', nullable=False),
    sa.Column('locale', sa.String(length=2), server_default='uk', nullable=False),
    sa.Column('unit_system', sa.String(length=8), server_default='metric', nullable=False),
    sa.Column('timezone', sa.String(length=64), server_default='Europe/Kyiv', nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('consent_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("locale IN ('uk', 'en')", name=op.f('ck_users_locale')),
    sa.CheckConstraint("role IN ('user', 'admin')", name=op.f('ck_users_role')),
    sa.CheckConstraint("unit_system IN ('metric', 'imperial')", name=op.f('ck_users_unit_system')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('audit_log',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('action', sa.String(length=64), nullable=False),
    sa.Column('details', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_audit_log_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_log'))
    )
    op.create_table('limit_profiles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('owner_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('temp_min', sa.Numeric(precision=4, scale=1), nullable=False),
    sa.Column('temp_max', sa.Numeric(precision=4, scale=1), nullable=False),
    sa.Column('ph_min', sa.Numeric(precision=4, scale=2), nullable=False),
    sa.Column('ph_max', sa.Numeric(precision=4, scale=2), nullable=False),
    sa.Column('level_min', sa.Numeric(precision=4, scale=1), nullable=False),
    sa.Column('level_max', sa.Numeric(precision=4, scale=1), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('level_min >= 0 AND level_min < level_max AND level_max <= 100', name=op.f('ck_limit_profiles_level_range')),
    sa.CheckConstraint('ph_min >= 0 AND ph_min < ph_max AND ph_max <= 14', name=op.f('ck_limit_profiles_ph_range')),
    sa.CheckConstraint('temp_min < temp_max', name=op.f('ck_limit_profiles_temp_range')),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_limit_profiles_owner_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_limit_profiles')),
    sa.UniqueConstraint('owner_id', 'name', name='uq_limit_profiles_owner_id_name')
    )
    op.create_table('system_settings',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('value', sa.Text(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_system_settings_updated_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_system_settings'))
    )
    op.create_table('aquariums',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('owner_id', sa.Integer(), nullable=False),
    sa.Column('profile_id', sa.Integer(), nullable=True),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('volume_l', sa.Numeric(precision=7, scale=1), nullable=False),
    sa.Column('water_type', sa.String(length=10), nullable=False),
    sa.Column('photo_path', sa.String(length=255), nullable=True),
    sa.Column('qr_token', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("water_type IN ('fresh', 'marine')", name=op.f('ck_aquariums_water_type')),
    sa.CheckConstraint('volume_l > 0', name=op.f('ck_aquariums_volume_positive')),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_aquariums_owner_id_users'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['profile_id'], ['limit_profiles.id'], name=op.f('fk_aquariums_profile_id_limit_profiles'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_aquariums')),
    sa.UniqueConstraint('qr_token', name=op.f('uq_aquariums_qr_token'))
    )
    op.create_table('devices',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('aquarium_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('api_key_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('firmware_version', sa.String(length=20), nullable=True),
    sa.Column('interval_s', sa.Integer(), server_default='60', nullable=False),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('interval_s BETWEEN 10 AND 3600', name=op.f('ck_devices_interval_range')),
    sa.ForeignKeyConstraint(['aquarium_id'], ['aquariums.id'], name=op.f('fk_devices_aquarium_id_aquariums'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_devices')),
    sa.UniqueConstraint('api_key_hash', name=op.f('uq_devices_api_key_hash')),
    sa.UniqueConstraint('aquarium_id', name=op.f('uq_devices_aquarium_id'))
    )
    op.create_table('maintenance_records',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('aquarium_id', sa.Integer(), nullable=False),
    sa.Column('type', sa.String(length=16), nullable=False),
    sa.Column('performed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('photo_path', sa.String(length=255), nullable=True),
    sa.Column('llm_summary', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("type IN ('water_change', 'filter_cleaning', 'other')", name=op.f('ck_maintenance_records_type')),
    sa.ForeignKeyConstraint(['aquarium_id'], ['aquariums.id'], name=op.f('fk_maintenance_records_aquarium_id_aquariums'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_maintenance_records'))
    )
    op.create_table('calibrations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('device_id', sa.Integer(), nullable=False),
    sa.Column('metric', sa.String(length=12), nullable=False),
    sa.Column('ref1', sa.Numeric(precision=6, scale=3), nullable=False),
    sa.Column('raw1', sa.Numeric(precision=8, scale=3), nullable=False),
    sa.Column('ref2', sa.Numeric(precision=6, scale=3), nullable=True),
    sa.Column('raw2', sa.Numeric(precision=8, scale=3), nullable=True),
    sa.Column('performed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("metric IN ('ph', 'temperature')", name=op.f('ck_calibrations_metric')),
    sa.CheckConstraint('(ref2 IS NULL) = (raw2 IS NULL)', name=op.f('ck_calibrations_second_point_pair')),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], name=op.f('fk_calibrations_device_id_devices'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_calibrations'))
    )
    op.create_table('measurements',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('device_id', sa.Integer(), nullable=True),
    sa.Column('aquarium_id', sa.Integer(), nullable=False),
    sa.Column('metric', sa.String(length=12), nullable=False),
    sa.Column('value', sa.Numeric(precision=8, scale=3), nullable=False),
    sa.Column('raw_value', sa.Numeric(precision=8, scale=3), nullable=True),
    sa.Column('quality', sa.String(length=10), server_default='unchecked', nullable=False),
    sa.Column('measured_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("metric IN ('temperature', 'ph', 'level', 'leak')", name=op.f('ck_measurements_metric')),
    sa.CheckConstraint("quality IN ('unchecked', 'valid', 'suspect', 'invalid')", name=op.f('ck_measurements_quality')),
    sa.ForeignKeyConstraint(['aquarium_id'], ['aquariums.id'], name=op.f('fk_measurements_aquarium_id_aquariums'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], name=op.f('fk_measurements_device_id_devices'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_measurements')),
    sa.UniqueConstraint('device_id', 'metric', 'measured_at', name='uq_measurements_device_metric_time')
    )
    op.create_index('ix_measurements_aquarium_metric_time', 'measurements', ['aquarium_id', 'metric', 'measured_at'], unique=False)
    op.create_table('events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('measurement_id', sa.BigInteger(), nullable=False),
    sa.Column('type', sa.String(length=14), nullable=False),
    sa.Column('status', sa.String(length=12), server_default='active', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('last_notified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('active', 'acknowledged', 'resolved')", name=op.f('ck_events_status')),
    sa.CheckConstraint("type IN ('out_of_range', 'leak', 'sensor_fault')", name=op.f('ck_events_type')),
    sa.ForeignKeyConstraint(['measurement_id'], ['measurements.id'], name=op.f('fk_events_measurement_id_measurements'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_events'))
    )

    # Початкові значення системних параметрів
    settings_table = sa.table("system_settings", sa.column("key", sa.String), sa.column("value", sa.Text))
    op.bulk_insert(
        settings_table,
        [
            {"key": "default_interval_s", "value": "60"},
            {"key": "raw_retention_days", "value": "90"},
            {"key": "calibration_interval_days", "value": "30"},
            {"key": "llm_daily_limit", "value": "50"},
        ],
    )


def downgrade() -> None:
    op.drop_table('events')
    op.drop_index('ix_measurements_aquarium_metric_time', table_name='measurements')
    op.drop_table('measurements')
    op.drop_table('calibrations')
    op.drop_table('maintenance_records')
    op.drop_table('devices')
    op.drop_table('aquariums')
    op.drop_table('system_settings')
    op.drop_table('limit_profiles')
    op.drop_table('audit_log')
    op.drop_table('users')
