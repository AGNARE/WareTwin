"""Оповещения: правила поверх состояния склада.

Каждое оповещение — это вопрос «что требует внимания прямо сейчас».
Правила намеренно простые и объяснимые: их можно показать на защите
и легко расширить (телеграм, почта, вебхук).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Dock, EventLog, Inbound, Inventory, Shipment, SimClock,
                      Site, Sku, Truck)

router = APIRouter(prefix="/api", tags=["alerts"])


def _clock(minute: float) -> str:
    total = int(round(minute)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


@router.get("/alerts")
def alerts(site: str = "WH-01", db: Session = Depends(get_db)) -> dict:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return {"items": [], "counts": {"warn": 0, "info": 0}}

    clock = db.get(SimClock, 1)
    now_abs = ((clock.day - 1) * 1440 + clock.minute) if clock else 0.0
    items: list[dict] = []

    def add(kind: str, severity: str, title: str, detail: str,
            page: str, query: str = "") -> None:
        items.append({
            "id": f"{kind}-{len(items)}",
            "kind": kind,
            "severity": severity,
            "title": title,
            "detail": detail,
            "page": page,
            "query": query,
        })

    # 1. Отправки, которые не успеют к обещанному сроку
    shipments = list(db.scalars(select(Shipment).where(
        Shipment.site_id == site_row.id, Shipment.status != "delivered")))
    for row in shipments:
        if row.planned_delivery and row.promised_delivery \
                and row.planned_delivery > row.promised_delivery:
            late_by = int(row.planned_delivery - row.promised_delivery)
            add("shipment_risk", "warn",
                f"{row.code} опоздает на {late_by} мин",
                f"{row.counterparty}: обещано {_clock(row.promised_delivery)}, "
                f"прогноз {_clock(row.planned_delivery)}",
                "shipments", row.code)

    # 2. Товары ниже точки заказа
    skus = {s.id: s for s in db.scalars(select(Sku))}
    low = [row for row in db.scalars(select(Inventory).where(Inventory.site_id == site_row.id))
           if row.qty <= row.reorder_level]
    for row in low[:4]:
        sku = skus.get(row.sku_id)
        if sku is None:
            continue
        add("stock_low", "warn",
            f"{sku.name}: остаток ниже нормы",
            f"{row.qty} ед. при точке заказа {row.reorder_level}",
            "inventory", sku.code)

    # 3. Склад почти заполнен
    stock = sum(row.qty for row in db.scalars(
        select(Inventory).where(Inventory.site_id == site_row.id)))
    capacity = max(site_row.capacity_pallets, 1)
    if stock >= capacity * 0.85:
        add("capacity", "info",
            "Склад заполнен на 85% и больше",
            f"{stock} из {capacity} паллетомест",
            "sites")

    # 4. Очередь на КПП при занятых доках
    waiting = list(db.scalars(select(Truck).where(
        Truck.site_id == site_row.id, Truck.status == "at_gate")))
    docks = list(db.scalars(select(Dock).where(Dock.site_id == site_row.id)))
    free = [d for d in docks if d.status == "free"]
    if waiting and not free:
        add("gate_queue", "warn",
            f"{len(waiting)} машины ждут док",
            "все доки заняты — машины стоят на КПП",
            "shipments")

    # 4a. Машина ждёт дольше допустимого — главное оповещение сценария
    from ..sim import engine as sim_engine

    limit = (sim_engine.DEMO_WAIT_LIMIT_MIN
             if site_row.code == sim_engine.DEMO_SITE_CODE else sim_engine.WAIT_LIMIT_MIN)
    for truck in waiting:
        if truck.gate_arrived_abs and now_abs - truck.gate_arrived_abs > limit:
            minutes = int(now_abs - truck.gate_arrived_abs)
            add("queue_wait", "warn",
                f"{truck.code} ждёт {minutes} мин",
                f"{truck.carrier}, груз: {truck.cargo} — превышено допустимое ожидание ({limit} мин)",
                "shipments", truck.code)

    # 4b. Доки почти заняты — повод проверить расписание
    busy = len([d for d in docks if d.status != "free"])
    if busy >= max(1, len(docks) - 1):
        add("dock_pressure", "info",
            f"Занято доков: {busy} из {len(docks)}",
            "свободных мест почти нет — новая машина встанет в очередь",
            "shipments")

    # 5. Поставка не приехала вовремя
    for row in db.scalars(select(Inbound).where(
            Inbound.site_id == site_row.id, Inbound.status == "expected")):
        if row.eta_abs and now_abs - row.eta_abs > 15:
            add("inbound_late", "warn",
                f"{row.code} опаздывает",
                f"{row.supplier}: ожидали в {_clock(row.eta_abs)}, машины нет",
                "inbound", row.code)

    # 6. Камера зафиксировала долгий простой
    recent_cv = db.scalar(select(func.count()).select_from(EventLog).where(
        EventLog.site_id == site_row.id,
        EventLog.type == "CV_LONG_DWELL",
        EventLog.abs_minute >= now_abs - 120))
    if recent_cv:
        last = db.scalar(select(EventLog).where(
            EventLog.site_id == site_row.id, EventLog.type == "CV_LONG_DWELL")
            .order_by(EventLog.id.desc()))
        add("cv_dwell", "info",
            "Камера: объект долго стоит в зоне",
            last.message.replace("CV: ", "") if last else "",
            "cameras")

    # 7. Камера молчит: за сутки ни одного события
    cv_today = db.scalar(select(func.count()).select_from(EventLog).where(
        EventLog.site_id == site_row.id,
        EventLog.type.like("CV_%"),
        EventLog.abs_minute >= now_abs - 1440))
    if not cv_today:
        add("cv_silent", "info",
            "Камера не присылала событий за сутки",
            "проверьте подключение, ракурс и что детектор видит зону доков",
            "cameras")

    counts = {"warn": len([i for i in items if i["severity"] == "warn"]),
              "info": len([i for i in items if i["severity"] == "info"])}
    return {"items": items, "counts": counts}
