"""API страниц платформы: обзор площадок, товары, отправки, аналитика."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Dock, EventLog, Inbound, Inventory, KpiPoint, Pallet,
                       Shipment, SimClock, Sku, Site, Truck)
from ..sim import engine

router = APIRouter(prefix="/api", tags=["pages"])


def _hhmm(minute: float | None) -> str | None:
    """Время для карточек: None, если значения нет (0 — это «не задано»)."""
    if not minute:
        return None
    return _clock(minute)


def _clock(minute: float) -> str:
    total = int(round(minute)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> list[dict]:
    """Сводка по всем площадкам — для страницы «Площадки»."""
    result: list[dict] = []
    for site in db.scalars(select(Site).order_by(Site.id)):
        snap = engine.snapshot(db, site.code)
        kpi = snap["kpi"]
        result.append({
            "code": site.code,
            "name": site.name,
            "kind": site.kind,
            "city": site.city,
            "kpi": kpi,
            "clock": snap["clock"]["time"],
            "events": snap["events"][:3],
        })
    return result


@router.get("/inventory")
def inventory(site: str = "WH-01", q: str = "", only_low: bool = False,
              db: Session = Depends(get_db)) -> dict:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return {"items": [], "total_qty": 0, "low_count": 0, "capacity": 0}

    skus = {s.id: s for s in db.scalars(select(Sku))}
    rows = list(db.scalars(select(Inventory).where(Inventory.site_id == site_row.id)))
    pallets = dict(db.execute(
        select(Pallet.sku_id, func.count()).where(
            Pallet.site_id == site_row.id, Pallet.location == "floor").group_by(Pallet.sku_id)
    ).all())

    items = []
    for row in rows:
        sku = skus.get(row.sku_id)
        if sku is None:
            continue
        status = "low" if row.qty <= row.reorder_level else "ok"
        items.append({
            "code": sku.code,
            "name": sku.name,
            "category": sku.category,
            "qty": row.qty,
            "reorder_level": row.reorder_level,
            "status": status,
            "pallets": pallets.get(row.sku_id, 0),
            "share": round(row.qty / max(site_row.capacity_pallets, 1) * 100, 1),
        })

    if q:
        needle = q.lower()
        items = [i for i in items if needle in i["name"].lower() or needle in i["code"].lower()]
    if only_low:
        items = [i for i in items if i["status"] == "low"]

    items.sort(key=lambda i: (i["status"] != "low", i["name"]))
    return {
        "items": items,
        "total_qty": sum(i["qty"] for i in items),
        "low_count": len([i for i in items if i["status"] == "low"]),
        "capacity": site_row.capacity_pallets,
    }


@router.get("/shipments")
def shipments(site: str = "WH-01", status: str = "", limit: int = 50,
              db: Session = Depends(get_db)) -> list[dict]:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return []

    query = select(Shipment).where(Shipment.site_id == site_row.id)
    if status:
        query = query.where(Shipment.status == status)
    rows = list(db.scalars(query.order_by(Shipment.id.desc()).limit(limit)))
    trucks = {t.id: t for t in db.scalars(select(Truck).where(Truck.site_id == site_row.id))}
    docks = {d.id: d.code for d in db.scalars(select(Dock).where(Dock.site_id == site_row.id))}

    result = []
    for row in rows:
        risk = bool(row.planned_delivery and row.promised_delivery
                    and row.planned_delivery > row.promised_delivery)
        result.append({
            "code": row.code,
            "status": row.status,
            "counterparty": row.counterparty,
            "pallets": row.pallets,
            "created": _hhmm(row.created_minute),
            "loaded": _hhmm(row.loaded_minute),
            "planned": _hhmm(row.planned_delivery),
            "promised": _hhmm(row.promised_delivery),
            "on_time": row.on_time,
            "risk": risk,
            "truck": trucks[row.truck_id].code if row.truck_id in trucks else None,
            "truck_status": trucks[row.truck_id].status if row.truck_id in trucks else None,
            "dock": docks.get(trucks[row.truck_id].dock_id) if row.truck_id in trucks else None,
        })
    return result


@router.get("/search")
def search(q: str = "", site: str = "WH-01", db: Session = Depends(get_db)) -> dict:
    """Поиск по складу: отправки, машины, товары, события."""
    needle = q.strip().lower()
    if len(needle) < 2:
        return {"results": []}

    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return {"results": []}

    results: list[dict] = []

    for row in db.scalars(select(Shipment).where(Shipment.site_id == site_row.id)
                          .order_by(Shipment.id.desc()).limit(200)):
        if needle in row.code.lower() or needle in row.counterparty.lower():
            results.append({
                "kind": "shipment", "icon": "truck",
                "title": row.code, "subtitle": f"{row.counterparty} · {row.status}",
                "page": "shipments", "query": row.code,
            })

    for row in db.scalars(select(Truck).where(Truck.site_id == site_row.id)):
        if needle in row.code.lower() or needle in row.carrier.lower():
            results.append({
                "kind": "truck", "icon": "truck",
                "title": row.code, "subtitle": f"{row.carrier} · {row.status}",
                "page": "shipments", "query": row.code,
            })

    for row in db.scalars(select(Sku)):
        if needle in row.code.lower() or needle in row.name.lower():
            results.append({
                "kind": "sku", "icon": "box",
                "title": row.name, "subtitle": row.code,
                "page": "inventory", "query": row.code,
            })

    for row in db.scalars(select(EventLog).where(EventLog.site_id == site_row.id)
                          .order_by(EventLog.id.desc()).limit(150)):
        if needle in row.message.lower():
            results.append({
                "kind": "event", "icon": "event",
                "title": row.message, "subtitle": row.type,
                "page": "events", "query": row.message.split(" ")[0],
            })

    return {"results": results[:14]}


@router.get("/inbound")
def inbound(site: str = "WH-01", limit: int = 40,
            db: Session = Depends(get_db)) -> dict:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return {"items": [], "expected": 0, "unloading": 0, "done_today": 0}

    docks = {d.id: d.code for d in db.scalars(select(Dock).where(Dock.site_id == site_row.id))}
    rows = list(db.scalars(select(Inbound).where(Inbound.site_id == site_row.id)
                           .order_by(Inbound.id.desc()).limit(limit)))

    items = []
    for row in rows:
        progress = 0
        if row.status == "unloading" and row.unloading_abs:
            progress = 40
        elif row.status == "done":
            progress = 100

        cycle = None
        if row.done_abs and row.arrived_abs:
            cycle = round(row.done_abs - row.arrived_abs, 1)

        items.append({
            "code": row.code,
            "supplier": row.supplier,
            "cycle": cycle,
            "pallets": row.pallets,
            "status": row.status,
            "dock": docks.get(row.dock_id) if row.dock_id else None,
            "eta": _clock(row.eta_abs) if row.eta_abs else None,
            "arrived": _clock(row.arrived_abs) if row.arrived_abs else None,
            "done": _clock(row.done_abs) if row.done_abs else None,
            "progress": progress,
        })

    return {
        "items": items,
        "expected": len([i for i in items if i["status"] == "expected"]),
        "unloading": len([i for i in items if i["status"] == "unloading"]),
        "done_today": len([i for i in items if i["status"] == "done"]),
    }


@router.get("/shipments/{code}")
def shipment_detail(code: str, db: Session = Depends(get_db)) -> dict:
    """Карточка отправки: машина, паллеты и история событий."""
    # код в URL приходит без "#" — приводим к виду в базе
    key = code if code.startswith("#") else f"#{code}"
    row = db.scalar(select(Shipment).where(Shipment.code == key))
    if row is None:
        raise HTTPException(status_code=404, detail="отправка не найдена")

    truck = db.get(Truck, row.truck_id) if row.truck_id else None
    dock = db.get(Dock, truck.dock_id) if truck and truck.dock_id else None
    pallets = list(db.scalars(select(Pallet).where(Pallet.truck_id == truck.id))) if truck else []

    events = list(db.scalars(
        select(EventLog).where(EventLog.site_id == row.site_id,
                               EventLog.message.like(f"%{code}%"))
        .order_by(EventLog.id.desc()).limit(20)))

    clock = db.get(SimClock, 1)
    abs_now = ((clock.day - 1) * 1440 + clock.minute) if clock else 0.0

    return {
        "code": row.code,
        "status": row.status,
        "counterparty": row.counterparty,
        "pallets_count": row.pallets,
        "created": _hhmm(row.created_minute),
        "loaded": _hhmm(row.loaded_minute),
        "planned": _hhmm(row.planned_delivery),
        "promised": _hhmm(row.promised_delivery),
        "on_time": row.on_time,
        "risk": bool(row.planned_delivery and row.promised_delivery
                     and row.planned_delivery > row.promised_delivery),
        "delay_min": (int(abs_now - row.promised_delivery)
                      if row.status != "delivered" and row.promised_delivery
                      and abs_now > row.promised_delivery else 0),
        "truck": ({"code": truck.code, "carrier": truck.carrier,
                   "status": truck.status, "dock": dock.code if dock else None}
                  if truck else None),
        "pallets": [{"code": p.code, "qty": p.qty} for p in pallets][:12],
        "events": [{"time": _clock(e.minute), "type": e.type, "message": e.message,
                    "severity": e.severity} for e in events],
    }


@router.get("/analytics")
def analytics(site: str = "WH-01", points: int = 200,
              db: Session = Depends(get_db)) -> dict:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return {"points": []}

    rows = list(db.scalars(
        select(KpiPoint).where(KpiPoint.site_id == site_row.id)
        .order_by(KpiPoint.abs_minute.desc()).limit(points)))
    rows.reverse()

    return {
        "site": site_row.code,
        "points": [
            {
                "minute": int(row.abs_minute),
                "time": _clock(row.abs_minute),
                "on_time": row.on_time_pct,
                "dwell": row.dwell_min,
                "trucks": row.trucks_on_site,
                "docks": row.docks_used,
                "stock": row.stock,
                "outbound": row.outbound,
            }
            for row in rows
        ],
    }
