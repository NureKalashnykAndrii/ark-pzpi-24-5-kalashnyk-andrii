"""ORM-моделі SQLAlchemy 2 — 11 таблиць системи AquaStar."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# Допустимі значення перелічень (зберігаються як VARCHAR + CHECK)
ROLES = ("user", "admin")
LOCALES = ("uk", "en")
UNIT_SYSTEMS = ("metric", "imperial")
WATER_TYPES = ("fresh", "marine")
METRICS = ("temperature", "ph", "level", "leak")
QUALITIES = ("unchecked", "valid", "suspect", "invalid")
EVENT_TYPES = ("out_of_range", "leak", "sensor_fault")
MAINTENANCE_TYPES = ("water_change", "filter_cleaning", "other")
CALIBRATION_METRICS = ("ph", "temperature")
PERIODS = ("hour", "day")


def _in(column: str, values: tuple[str, ...]) -> str:
    """Формує текст CHECK-умови «column IN (...)»."""
    items = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({items})"


def _created_at() -> Mapped[datetime]:
    """Стовпець created_at: час створення запису, значення ставить БД."""
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class User(Base):
    """Користувач системи (власник акваріумів або адміністратор)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_in("role", ROLES), name="role"),
        CheckConstraint(_in("locale", LOCALES), name="locale"),
        CheckConstraint(_in("unit_system", UNIT_SYSTEMS), name="unit_system"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, server_default="user")
    locale: Mapped[str] = mapped_column(String(2), nullable=False, server_default="uk")
    unit_system: Mapped[str] = mapped_column(String(8), nullable=False, server_default="metric")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default="Europe/Kyiv")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = _created_at()

    profiles: Mapped[list["LimitProfile"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )
    aquariums: Mapped[list["Aquarium"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )


class LimitProfile(Base):
    """Профіль допустимих меж (температура, pH, рівень води)."""

    __tablename__ = "limit_profiles"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_limit_profiles_owner_id_name"),
        CheckConstraint("temp_min < temp_max", name="temp_range"),
        CheckConstraint("ph_min >= 0 AND ph_min < ph_max AND ph_max <= 14", name="ph_range"),
        CheckConstraint("level_min >= 0 AND level_min < level_max AND level_max <= 100", name="level_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    temp_min: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    temp_max: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    ph_min: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    ph_max: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    level_min: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    level_max: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    created_at: Mapped[datetime] = _created_at()

    owner: Mapped[User] = relationship(back_populates="profiles")


class Aquarium(Base):
    """Акваріум користувача."""

    __tablename__ = "aquariums"
    __table_args__ = (
        CheckConstraint("volume_l > 0", name="volume_positive"),
        CheckConstraint(_in("water_type", WATER_TYPES), name="water_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("limit_profiles.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    volume_l: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    water_type: Mapped[str] = mapped_column(String(10), nullable=False)
    photo_path: Mapped[str | None] = mapped_column(String(255))
    qr_token: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    created_at: Mapped[datetime] = _created_at()

    owner: Mapped[User] = relationship(back_populates="aquariums")
    profile: Mapped[LimitProfile | None] = relationship()
    device: Mapped["Device | None"] = relationship(
        back_populates="aquarium", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )


class Device(Base):
    """Вимірювальний вузол ESP32 (один на акваріум)."""

    __tablename__ = "devices"
    __table_args__ = (CheckConstraint("interval_s BETWEEN 10 AND 3600", name="interval_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    aquarium_id: Mapped[int] = mapped_column(
        ForeignKey("aquariums.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    api_key_hash: Mapped[str] = mapped_column(CHAR(64), unique=True, nullable=False)
    firmware_version: Mapped[str | None] = mapped_column(String(20))
    interval_s: Mapped[int] = mapped_column(Integer, nullable=False, server_default="60")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = _created_at()

    aquarium: Mapped[Aquarium] = relationship(back_populates="device")
    calibrations: Mapped[list["Calibration"]] = relationship(
        back_populates="device", cascade="all, delete-orphan", passive_deletes=True
    )


class Measurement(Base):
    """Одне показання датчика (значення після калібрування + сире значення)."""

    __tablename__ = "measurements"
    __table_args__ = (
        CheckConstraint(_in("metric", METRICS), name="metric"),
        CheckConstraint(_in("quality", QUALITIES), name="quality"),
        # Повторне надсилання буфера з ESP32 не створює дублікатів
        UniqueConstraint("device_id", "metric", "measured_at", name="uq_measurements_device_metric_time"),
        # Індекс для побудови графіків
        Index("ix_measurements_aquarium_metric_time", "aquarium_id", "metric", "measured_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"))
    aquarium_id: Mapped[int] = mapped_column(ForeignKey("aquariums.id", ondelete="CASCADE"), nullable=False)
    metric: Mapped[str] = mapped_column(String(12), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    raw_value: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    quality: Mapped[str] = mapped_column(String(10), nullable=False, server_default="unchecked")
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    aquarium: Mapped[Aquarium] = relationship()


class Event(Base):
    """Подія: вихід за межі, протікання або несправність датчика.

    Статус не зберігається, а обчислюється з дат: resolved_at → 'resolved',
    інакше acknowledged_at → 'acknowledged', інакше 'active'.
    """

    __tablename__ = "events"
    __table_args__ = (CheckConstraint(_in("type", EVENT_TYPES), name="type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    measurement_id: Mapped[int] = mapped_column(ForeignKey("measurements.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(String(14), nullable=False)
    created_at: Mapped[datetime] = _created_at()
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    measurement: Mapped[Measurement] = relationship()


class MaintenanceRecord(Base):
    """Запис журналу обслуговування акваріума."""

    __tablename__ = "maintenance_records"
    __table_args__ = (CheckConstraint(_in("type", MAINTENANCE_TYPES), name="type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    aquarium_id: Mapped[int] = mapped_column(ForeignKey("aquariums.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    photo_path: Mapped[str | None] = mapped_column(String(255))
    llm_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()

    aquarium: Mapped[Aquarium] = relationship()


class Calibration(Base):
    """Калібрування датчика за однією або двома еталонними точками."""

    __tablename__ = "calibrations"
    __table_args__ = (
        CheckConstraint(_in("metric", CALIBRATION_METRICS), name="metric"),
        CheckConstraint("(ref2 IS NULL) = (raw2 IS NULL)", name="second_point_pair"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    metric: Mapped[str] = mapped_column(String(12), nullable=False)
    ref1: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    raw1: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    ref2: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    raw2: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    device: Mapped[Device] = relationship(back_populates="calibrations")


class SystemSetting(Base):
    """Системний параметр «ключ — значення»."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class AuditLog(Base):
    """Журнал дій користувачів і адміністраторів."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()


class MeasurementAggregate(Base):
    """Агрегат показань за годину або добу (мінімум, максимум, середнє, кількість).

    Сирі показання зберігаються обмежений час, а агрегати — постійно.
    """

    __tablename__ = "measurement_aggregates"
    __table_args__ = (
        CheckConstraint(_in("metric", METRICS), name="metric"),
        CheckConstraint(_in("period", PERIODS), name="period"),
        UniqueConstraint("aquarium_id", "metric", "period", "bucket_start", name="uq_measurement_aggregates_bucket"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    aquarium_id: Mapped[int] = mapped_column(ForeignKey("aquariums.id", ondelete="CASCADE"), nullable=False)
    metric: Mapped[str] = mapped_column(String(12), nullable=False)
    period: Mapped[str] = mapped_column(String(4), nullable=False)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    min_value: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    max_value: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    avg_value: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
