"""Тесты симулятора: мир создаётся, время идёт, грузовики грузятся."""
from __future__ import annotations

import random

from sqlalchemy import func, select

from app.db import SessionLocal, init_db
from app.models import Dock, Inbound, Shipment, SimClock, Site, Sku, Truck
from app.sim import engine


def fresh_db():
    init_db()
    db = SessionLocal()
    engine.ensure_world(db, seed=3)
    return db


def test_world_is_seeded():
    db = fresh_db()
    assert db.scalar(select(func.count()).select_from(Site)) == 3
    assert db.scalar(select(func.count()).select_from(Dock)) == 18  # по 6 ворот на площадку
    assert db.scalar(select(func.count()).select_from(Sku)) == 8
    db.close()


def test_tick_advances_clock():
    db = fresh_db()
    start = engine.snapshot(db)["clock"]["minute"]
    engine.tick(db, random.Random(1), step=5)
    assert engine.snapshot(db)["clock"]["minute"] == start + 5
    db.close()


def test_trucks_move_through_pipeline():
    db = fresh_db()
    rng = random.Random(9)
    for _ in range(180):
        engine.tick(db, rng, step=1.0)

    statuses = {t.status for t in db.scalars(select(Truck))}
    assert statuses & {"docking", "loading", "departed", "at_gate", "en_route"}

    loaded = db.scalar(select(func.count()).select_from(Shipment).where(
        Shipment.loaded_minute.is_not(None))) or 0
    assert loaded > 0, "ни одна отправка не была погружена"

    delivered = db.scalar(select(func.count()).select_from(Shipment).where(
        Shipment.status == "delivered")) or 0
    assert delivered > 0, "ни одна отправка не была доставлена"
    db.close()


def test_snapshot_contract():
    db = fresh_db()
    rng = random.Random(5)
    for _ in range(60):
        engine.tick(db, rng, step=1.0)

    snap = engine.snapshot(db, "SL-01")
    for key in ("site", "clock", "kpi", "docks", "trucks", "pallets",
                "inventory", "shipments", "events", "layout"):
        assert key in snap, f"в снимке нет секции {key}"

    kpi = snap["kpi"]
    assert 0 <= kpi["on_time_pct"] <= 100
    assert kpi["docks_used"] <= kpi["docks_total"]
    assert snap["layout"]["docks"], "в layout нет доков"
    assert all("x" in d and "z" in d for d in snap["docks"])
    db.close()

def test_overnight_run_keeps_pipeline_alive():
    """Сутки+ симуляции: отправки не должны зависать в in_transit."""
    db = fresh_db()
    rng = random.Random(17)
    for _ in range(3000):
        engine.tick(db, rng, step=1.0)

    clock = db.get(SimClock, 1)
    abs_now = (clock.day - 1) * 1440 + clock.minute
    stuck = [s for s in db.scalars(select(Shipment).where(Shipment.status == "in_transit"))
             if abs_now - (s.loaded_minute or 0) > 240]
    assert not stuck, f"зависло {len(stuck)} отправок дольше 4 часов"

    delivered = db.scalar(select(func.count()).select_from(Shipment).where(
        Shipment.status == "delivered")) or 0
    assert delivered > 50, f"за сутки доставлено всего {delivered}"

    trucks = db.scalar(select(func.count()).select_from(Truck)) or 0
    assert trucks > 0, "на площадке не осталось машин"

    snap = engine.snapshot(db, "SL-01")
    assert snap["kpi"]["avg_dwell_min"] < 240
    db.close()


def test_inbound_lifecycle():
    """Поступления создаются, доезжают и размещаются, оставляя паллеты."""
    db = fresh_db()
    rng = random.Random(5)
    for _ in range(400):
        engine.tick(db, rng, step=1.0)

    rows = list(db.scalars(select(Inbound)))
    assert rows, "поступления не создаются"
    assert any(r.status == "done" for r in rows), "ни одно поступление не размещено"

    done = [r for r in rows if r.status == "done" and r.done_abs and r.arrived_abs]
    assert done, "нет завершённых поступлений"
    assert all(r.done_abs >= r.arrived_abs for r in done)
    db.close()