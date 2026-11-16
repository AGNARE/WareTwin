"""Экспорт данных в CSV — то, что уносят с собой на совещание.

Отдаём с BOM, иначе Excel открывает русские буквы кракозябрами.
"""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Dock, EventLog, Inbound, Inventory, KpiPoint, Shipment,
                      SimClock, Site, Sku, Truck)

router = APIRouter(prefix="/api/export", tags=["export"])

BOM = "\ufeff"


def _csv(rows: list[list[str]], filename: str) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerows(rows)
    return Response(
        content=BOM + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _clock(value: float | None) -> str:
    if not value:
        return ""
    total = int(round(value)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


@router.get("/shipments")
def export_shipments(site: str = "WH-01", db: Session = Depends(get_db)) -> Response:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    rows = [["Код", "Статус", "Получатель", "Паллет", "Собран", "Погружен",
             "Обещано", "Прогноз", "В срок"]]
    for row in db.scalars(select(Shipment).where(Shipment.site_id == site_row.id)
                          .order_by(Shipment.id.desc())):
        rows.append([
            row.code, row.status, row.counterparty, str(row.pallets),
            _clock(row.created_minute), _clock(row.loaded_minute),
            _clock(row.promised_delivery), _clock(row.planned_delivery),
            "" if row.on_time is None else ("да" if row.on_time else "нет"),
        ])
    return _csv(rows, f"shipments-{site}.csv")


@router.get("/inventory")
def export_inventory(site: str = "WH-01", db: Session = Depends(get_db)) -> Response:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    skus = {s.id: s for s in db.scalars(select(Sku))}
    rows = [["SKU", "Название", "Категория", "Остаток", "Точка заказа", "Статус"]]
    for row in db.scalars(select(Inventory).where(Inventory.site_id == site_row.id)):
        sku = skus.get(row.sku_id)
        rows.append([
            sku.code if sku else "", sku.name if sku else "", sku.category if sku else "",
            str(row.qty), str(row.reorder_level),
            "дефицит" if row.qty <= row.reorder_level else "в наличии",
        ])
    return _csv(rows, f"inventory-{site}.csv")


@router.get("/events")
def export_events(site: str = "WH-01", limit: int = Query(default=500, le=5000),
                  db: Session = Depends(get_db)) -> Response:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    rows = [["Время", "Тип", "Событие", "Важность"]]
    for row in db.scalars(select(EventLog).where(EventLog.site_id == site_row.id)
                          .order_by(EventLog.id.desc()).limit(limit)):
        rows.append([_clock(row.minute), row.type, row.message, row.severity])
    return _csv(rows, f"events-{site}.csv")


@router.get("/kpi")
def export_kpi(site: str = "WH-01", points: int = Query(default=288, le=2000),
               db: Session = Depends(get_db)) -> Response:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    rows = [["Время", "В срок, %", "Цикл, мин", "Машин", "Доков занято",
             "Запас", "Отгрузок"]]
    for row in db.scalars(select(KpiPoint).where(KpiPoint.site_id == site_row.id)
                          .order_by(KpiPoint.abs_minute.desc()).limit(points)):
        rows.append([_clock(row.abs_minute), str(row.on_time_pct), str(row.dwell_min),
                     str(row.trucks_on_site), str(row.docks_used),
                     str(row.stock), str(row.outbound)])
    return _csv(rows, f"kpi-{site}.csv")


@router.get("/inbound")
def export_inbound(site: str = "WH-01", db: Session = Depends(get_db)) -> Response:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    rows = [["Код", "Поставщик", "Паллет", "Ожидается", "Прибыл", "Размещено", "Статус"]]
    for row in db.scalars(select(Inbound).where(Inbound.site_id == site_row.id)
                          .order_by(Inbound.id.desc())):
        rows.append([row.code, row.supplier, str(row.pallets),
                     _clock(row.eta_abs), _clock(row.arrived_abs),
                     _clock(row.done_abs), row.status])
    return _csv(rows, f"inbound-{site}.csv")
