"""Действия пользователя: то, что меняет состояние склада, а не только смотрит.

Каждое действие пишет событие с префиксом ACTION_ — по нему видно, кто и когда
вмешался в процесс. Это важно и для демо, и для разбора инцидентов.
"""
from __future__ import annotations

import random

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_roles
from ..db import get_db
from ..models import Dock, Inbound, SimClock, Site, Truck
from ..sim import engine, layout as L

router = APIRouter(prefix="/api/actions", tags=["actions"],
                   dependencies=[Depends(require_roles("dispatcher", "admin"))])
DEFAULT_ACTOR = "OPS"


def _deny_viewer(payload: dict) -> None:
    """Роль «наблюдатель» не имеет права менять состояние склада."""
    if str(payload.get("role", "")).lower() in ("viewer", "наблюдатель"):
        raise HTTPException(status_code=403,
                            detail="роль «наблюдатель» не может менять склад")


def _context(db: Session, site_code: str) -> tuple[Site, float, float]:
    site = db.scalar(select(Site).where(Site.code == site_code))
    if site is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")
    clock = db.get(SimClock, 1)
    minute = clock.minute if clock else 0.0
    abs_minute = ((clock.day - 1) * 1440 + minute) if clock else minute
    return site, minute, abs_minute


@router.post("/reassign-dock")
def reassign_dock(payload: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    """Переставить машину на свободный док."""
    site, minute, abs_minute = _context(db, str(payload.get("site", "WH-01")))
    truck_code = str(payload.get("truck", ""))
    actor = str(payload.get("actor") or DEFAULT_ACTOR)
    _deny_viewer(payload)

    truck = db.scalar(select(Truck).where(
        Truck.site_id == site.id, Truck.code == truck_code))
    if truck is None:
        raise HTTPException(status_code=404, detail="машина не найдена")
    if truck.status not in ("docking", "loading"):
        raise HTTPException(status_code=409, detail="машина не у дока")

    docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id)))
    target = next((d for d in docks if d.status == "free"), None)
    if target is None:
        raise HTTPException(status_code=409, detail="нет свободных доков")

    old = db.get(Dock, truck.dock_id) if truck.dock_id else None
    old_code = old.code if old else "—"
    if old is not None:
        old.status = "free"

    target.status = "docking"
    truck.dock_id = target.id
    truck.x, truck.z = L.truck_dock_position(target.x)
    truck.status = "docking"
    truck.eta_minute = 2.0
    truck.loading_started = None

    engine._event(db, site, minute, "ACTION_DOCK_REASSIGNED",
                  f"{actor}: {truck.code} переставлен с {old_code} на {target.code}",
                  "warn")
    db.commit()

    return {"ok": True, "dock": target.code, "from": old_code, "truck": truck.code}


@router.get("/dock-options")
def dock_options(site: str = "WH-01", truck: str = "",
                 db: Session = Depends(get_db)) -> dict:
    """Варианты доков для ожидающей машины — с причиной отказа."""
    site_row = db.scalar(select(Site).where(Site.code == site))
    if site_row is None:
        raise HTTPException(status_code=404, detail="площадка не найдена")

    row = db.scalar(select(Truck).where(
        Truck.site_id == site_row.id, Truck.code == truck))
    if row is None:
        raise HTTPException(status_code=404, detail="машина не найдена")

    docks = list(db.scalars(select(Dock).where(Dock.site_id == site_row.id)
                            .order_by(Dock.id)))
    options = []
    for dock in docks:
        reason = engine.dock_reason(dock, row, site_row.cold_accepts_dry)
        fits = engine.dock_fits(dock, row, site_row.cold_accepts_dry)
        if not fits:
            group = "unsuitable"
        elif dock.status == "free":
            group = "free_suitable"
        else:
            group = "busy_suitable"
        options.append({
            "code": dock.code,
            "kind": dock.kind,
            "status": dock.status,
            "available": group == "free_suitable",
            "reason": reason,
            "group": group,
        })

    return {
        "truck": row.code,
        "cargo": row.cargo,
        "status": row.status,
        "policy": {"cold_accepts_dry": site_row.cold_accepts_dry},
        "counts": {
            "free_suitable": len([o for o in options if o["group"] == "free_suitable"]),
            "busy_suitable": len([o for o in options if o["group"] == "busy_suitable"]),
            "unsuitable": len([o for o in options if o["group"] == "unsuitable"]),
        },
        "docks": options,
    }


@router.post("/assign-dock")
def assign_dock(payload: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    """Назначить ожидающей машине конкретный док. Ошибки объясняются словами."""
    site, minute, abs_minute = _context(db, str(payload.get("site", "WH-01")))
    _deny_viewer(payload)
    actor = str(payload.get("actor") or DEFAULT_ACTOR)

    truck = db.scalar(select(Truck).where(
        Truck.site_id == site.id, Truck.code == str(payload.get("truck", ""))))
    if truck is None:
        raise HTTPException(status_code=404, detail="машина не найдена")
    if truck.status != "at_gate":
        raise HTTPException(status_code=409,
                            detail="машина не в очереди: док можно назначить только ожидающей")

    dock = db.scalar(select(Dock).where(
        Dock.site_id == site.id, Dock.code == str(payload.get("dock", ""))))
    if dock is None:
        raise HTTPException(status_code=404, detail="док не найден")

    reason = engine.dock_reason(dock, truck, site.cold_accepts_dry)
    if reason:
        raise HTTPException(status_code=409, detail=f"док {dock.code} недоступен: {reason}")

    engine._dock_assign(db, site, truck, dock, minute, abs_minute, "manual")
    engine._event(db, site, minute, "ACTION_DOCK_ASSIGNED",
                  f"{actor}: {truck.code} назначен на {dock.code}", "ok")
    db.commit()

    return {"ok": True, "truck": truck.code, "dock": dock.code}


@router.post("/accept-inbound")
def accept_inbound(payload: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    """Досрочно подтвердить приёмку: паллеты сразу уходят на пол склада."""
    site, minute, abs_minute = _context(db, str(payload.get("site", "WH-01")))
    code = str(payload.get("code", ""))
    actor = str(payload.get("actor") or DEFAULT_ACTOR)
    _deny_viewer(payload)

    inbound = db.scalar(select(Inbound).where(
        Inbound.site_id == site.id, Inbound.code == code))
    if inbound is None:
        raise HTTPException(status_code=404, detail="поступление не найдено")
    if inbound.status == "done":
        return {"ok": True, "already": True, "pallets": 0}

    created = engine.complete_inbound(db, site, inbound, abs_minute, random.Random())
    engine._event(db, site, minute, "ACTION_INBOUND_ACCEPTED",
                  f"{actor}: приёмка {code} подтверждена вручную", "ok")
    db.commit()

    return {"ok": True, "pallets": created, "code": code}
