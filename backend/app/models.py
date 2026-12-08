"""Модель данных цифрового двойника склада.

Идея: база данных — единственный источник правды о состоянии склада.
Симулятор меняет строки, API отдаёт снимок, 3D-сцена только отрисовывает этот снимок.
"""
from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    """Пользователь платформы. Роль определяет доступ к действиям."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(80), default="")
    password_hash: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(16), default="dispatcher")  # admin | dispatcher | viewer
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)


class SimClock(Base):
    """Модельные часы: минута от начала суток и номер суток."""

    __tablename__ = "sim_clock"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    minute: Mapped[float] = mapped_column(Float, default=0.0)
    day: Mapped[int] = mapped_column(Integer, default=1)


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(32), default="distribution")
    city: Mapped[str] = mapped_column(String(80), default="")
    address: Mapped[str] = mapped_column(String(160), default="")
    capacity_pallets: Mapped[int] = mapped_column(Integer, default=2400)
    # Правило площадки: может ли холодовой док принимать обычный груз.
    # Это настройка, а не универсальное утверждение о логистике.
    cold_accepts_dry: Mapped[bool] = mapped_column(Boolean, default=True)

    docks: Mapped[list["Dock"]] = relationship(back_populates="site", cascade="all, delete-orphan")
    inventory: Mapped[list["Inventory"]] = relationship(back_populates="site", cascade="all, delete-orphan")


class Dock(Base):
    __tablename__ = "docks"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    code: Mapped[str] = mapped_column(String(16))
    # Позиция дока в мировых координатах (x — вдоль склада, z — вглубь двора)
    x: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="free")  # free | docking | loading
    # Тип дока: general — универсальный, cold — холодовой (только для грузов «cold»)
    kind: Mapped[str] = mapped_column(String(16), default="general")

    site: Mapped["Site"] = relationship(back_populates="docks")


class Sku(Base):
    __tablename__ = "skus"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(40), default="general")


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("skus.id"), index=True)
    qty: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=200)

    site: Mapped["Site"] = relationship(back_populates="inventory")
    sku: Mapped["Sku"] = relationship()


class Truck(Base):
    """Физический грузовик: едет, стоит на воротах, у дока, уезжает."""

    __tablename__ = "trucks"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    carrier: Mapped[str] = mapped_column(String(40))
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    dock_id: Mapped[int | None] = mapped_column(ForeignKey("docks.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="en_route")
    eta_minute: Mapped[float] = mapped_column(Float, default=0.0)
    x: Mapped[float] = mapped_column(Float, default=-60.0)
    z: Mapped[float] = mapped_column(Float, default=34.0)
    # Тип груза: dry — обычный, cold — холодовой (нужен холодовой док)
    cargo: Mapped[str] = mapped_column(String(16), default="dry")
    # Таймстемпы рейса (абсолютные минуты) — из них считаются метрики
    gate_arrived_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    dock_assigned_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    dock_arrived_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    loading_start_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    loading_end_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    departed_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    exited_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    heading: Mapped[float] = mapped_column(Float, default=0.0)
    loading_started: Mapped[float | None] = mapped_column(Float, nullable=True)
    loading_minutes: Mapped[float] = mapped_column(Float, default=6.0)


class Shipment(Base):
    """Бизнес-объект: отправка. Живёт дольше грузовика."""

    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    truck_id: Mapped[int | None] = mapped_column(ForeignKey("trucks.id"), nullable=True)
    direction: Mapped[str] = mapped_column(String(16), default="outbound")
    counterparty: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(16), default="picked")  # picked|loaded|in_transit|delivered
    pallets: Mapped[int] = mapped_column(Integer, default=0)
    created_minute: Mapped[float] = mapped_column(Float, default=0.0)
    loaded_minute: Mapped[float | None] = mapped_column(Float, nullable=True)
    # promised_delivery — срок, обещанный клиенту; planned_delivery — фактический прогноз
    promised_delivery: Mapped[float] = mapped_column(Float, default=0.0)
    planned_delivery: Mapped[float] = mapped_column(Float, default=0.0)
    delivered_minute: Mapped[float | None] = mapped_column(Float, nullable=True)
    on_time: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Pallet(Base):
    __tablename__ = "pallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("skus.id"))
    qty: Mapped[int] = mapped_column(Integer, default=0)
    location: Mapped[str] = mapped_column(String(16), default="floor")  # floor | truck
    truck_id: Mapped[int | None] = mapped_column(ForeignKey("trucks.id"), nullable=True)
    dock_id: Mapped[int | None] = mapped_column(ForeignKey("docks.id"), nullable=True)
    x: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[float] = mapped_column(Float, default=0.0)
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)


class Forklift(Base):
    __tablename__ = "forklifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    code: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="idle")  # idle | to_dock | loading
    x: Mapped[float] = mapped_column(Float, default=0.0)
    z: Mapped[float] = mapped_column(Float, default=0.0)
    heading: Mapped[float] = mapped_column(Float, default=0.0)
    battery: Mapped[float] = mapped_column(Float, default=92.0)
    target_x: Mapped[float] = mapped_column(Float, default=0.0)
    target_z: Mapped[float] = mapped_column(Float, default=0.0)


class Inbound(Base):
    """Поступление на склад: от ожидания машины до размещения паллет."""

    __tablename__ = "inbounds"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    supplier: Mapped[str] = mapped_column(String(80), default="")
    pallets: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="expected")
    dock_id: Mapped[int | None] = mapped_column(ForeignKey("docks.id"), nullable=True)
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)
    eta_abs: Mapped[float] = mapped_column(Float, default=0.0)
    arrived_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    unloading_abs: Mapped[float | None] = mapped_column(Float, nullable=True)
    done_abs: Mapped[float | None] = mapped_column(Float, nullable=True)


class KpiPoint(Base):
    """История KPI: одна точка на площадку каждые N модельных минут.

    Нужна для страницы аналитики: без истории графики строить не из чего.
    """

    __tablename__ = "kpi_points"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    abs_minute: Mapped[float] = mapped_column(Float, index=True)
    on_time_pct: Mapped[float] = mapped_column(Float, default=0.0)
    trucks_on_site: Mapped[int] = mapped_column(Integer, default=0)
    docks_used: Mapped[int] = mapped_column(Integer, default=0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    dwell_min: Mapped[float] = mapped_column(Float, default=0.0)
    outbound: Mapped[int] = mapped_column(Integer, default=0)


class EventLog(Base):
    """Журнал событий — основа для ленты событий в UI и для метрик."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"), index=True)
    minute: Mapped[float] = mapped_column(Float, default=0.0)
    abs_minute: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    type: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(200), default="")
    severity: Mapped[str] = mapped_column(String(16), default="info")

# --------------------------------------------------------------------------
# ML-админка: датасеты, кадры, разметка, запуски обучения, версии моделей
# --------------------------------------------------------------------------
class Dataset(Base):
    __tablename__ = "ml_datasets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    purpose: Mapped[str] = mapped_column(String(40), default="detection")
    classes: Mapped[str] = mapped_column(String(300), default="truck,forklift,pallet")
    description: Mapped[str] = mapped_column(String(300), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)
    created_by: Mapped[str] = mapped_column(String(40), default="")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)


class DatasetImage(Base):
    __tablename__ = "ml_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("ml_datasets.id"), index=True)
    filename: Mapped[str] = mapped_column(String(160), default="")
    path: Mapped[str] = mapped_column(String(300), default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(24), default="upload")  # upload | scene
    tags: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="unlabeled")  # unlabeled | labeled | review
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)


class Annotation(Base):
    __tablename__ = "ml_annotations"

    id: Mapped[int] = mapped_column(primary_key=True)
    image_id: Mapped[int] = mapped_column(ForeignKey("ml_images.id"), index=True)
    label: Mapped[str] = mapped_column(String(40))
    x: Mapped[float] = mapped_column(Float, default=0.0)
    y: Mapped[float] = mapped_column(Float, default=0.0)
    w: Mapped[float] = mapped_column(Float, default=0.0)
    h: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual | auto
    created_by: Mapped[str] = mapped_column(String(40), default="")


class TrainingRun(Base):
    __tablename__ = "ml_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("ml_datasets.id"), index=True)
    model: Mapped[str] = mapped_column(String(40), default="yolo11n")
    epochs: Mapped[int] = mapped_column(Integer, default=14)
    imgsz: Mapped[int] = mapped_column(Integer, default=448)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued|running|done|failed|cancelled
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    stage: Mapped[str] = mapped_column(String(40), default="в очереди")
    metrics: Mapped[str] = mapped_column(String(600), default="{}")
    log: Mapped[str] = mapped_column(String(2000), default="")
    started_abs: Mapped[float] = mapped_column(Float, default=0.0)
    finished_abs: Mapped[float] = mapped_column(Float, default=0.0)
    created_by: Mapped[str] = mapped_column(String(40), default="")
    demo: Mapped[bool] = mapped_column(Boolean, default=True)


class ModelVersion(Base):
    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("ml_runs.id"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("ml_datasets.id"))
    name: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(20), default="v1")
    map50: Mapped[float] = mapped_column(Float, default=0.0)
    weights: Mapped[str] = mapped_column(String(300), default="")
    promoted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_abs: Mapped[float] = mapped_column(Float, default=0.0)