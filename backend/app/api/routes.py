"""HTTP API цифрового двойника."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    Inbound,
    KpiPoint,
    Dock,
    EventLog,
    Forklift,
    Inventory,
    Pallet,
    Shipment,
    SimClock,
    Site,
    Sku,
    Truck,
)
from ..sim import engine

router = APIRouter(prefix="/api", tags=["twin"])

RESET_ORDER = (Inbound, KpiPoint, EventLog, Pallet, Shipment, Truck, Dock, Inventory,
               Forklift, Sku, Site, SimClock)


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/sites")
def sites(db: Session = Depends(get_db)) -> list[dict]:
    return [
        {"code": s.code, "name": s.name, "kind": s.kind, "city": s.city,
         "address": s.address, "capacity": s.capacity_pallets}
        for s in db.scalars(select(Site).order_by(Site.id))
    ]


@router.get("/state")
def state(site: str | None = Query(default=None), db: Session = Depends(get_db)) -> dict:
    data = engine.snapshot(db, site)
    if data.get("error") == "site not found":
        raise HTTPException(status_code=404,
                            detail=f"площадка {site} не найдена")
    if data.get("error"):
        raise HTTPException(status_code=503, detail=data["error"])
    return data


@router.post("/sim/reset")
def reset(db: Session = Depends(get_db)) -> dict:
    """Перезапуск демо: чистим мир и засеваем заново (утро первого дня)."""
    for model in RESET_ORDER:
        db.execute(delete(model))
    db.commit()
    engine.ensure_world(db)
    return {"status": "reset", "state": engine.snapshot(db)["clock"]}


@router.get("/events")
def events(site: str = "WH-01", limit: int = Query(default=20, ge=0, le=1000),
           type: str = "", q: str = "",
           db: Session = Depends(get_db)) -> list[dict]:
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        return []

    query = select(EventLog).where(EventLog.site_id == site_row.id)
    if type:
        query = query.where(EventLog.type == type)
    if q:
        query = query.where(EventLog.message.ilike(f"%{q}%"))
    rows = db.scalars(query.order_by(EventLog.id.desc()).limit(limit))
    def clock(value: float) -> str:
        total = int(round(value)) % 1440
        return f"{total // 60:02d}:{total % 60:02d}"

    return [
        {"time": clock(e.minute), "type": e.type, "message": e.message,
         "severity": e.severity}
        for e in rows
    ]
