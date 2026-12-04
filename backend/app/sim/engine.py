"""Симулятор склада: единственный «физический» источник событий.

Модель времени: тик = SIM_MINUTES_PER_TICK модельных минут.
Сутки — 1440 минут, старт в 08:00.
"""
from __future__ import annotations

import math
import random
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import SIM_MINUTES_PER_TICK, SIM_START_MINUTE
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
from . import layout as L

# Детерминированный генератор: один на процесс, сбрасывается вместе с демо
SIM_RNG = random.Random(7)

# Монотонные счётчики кодов: считаем не по числу строк, иначе после сброса
# и ручных объектов появляются дубликаты вида TRK-2326.
_SEQ = {"truck": 2300, "ship": 78400}


def next_code(kind: str) -> str:
    _SEQ[kind] += 1
    if kind == "truck":
        return f"TRK-{_SEQ[kind]}"
    return f"#SHP-{_SEQ[kind]}"


def reset_sequence() -> None:
    _SEQ["truck"] = 2300
    _SEQ["ship"] = 78400

CARRIERS = ["CargoVista", "Bluepeak", "Nordline", "WareTrack"]
SUPPLIERS = ["Bishkek Foods", "Tian Shan Textile", "Ala-Too Electronics",
             "Chuy Agro", "Naryn Metals"]

PARTNERS = [
    "Eastport Cold Chain",
    "Riverside Hub",
    "Westgate Robotics",
    "Northgate Retail",
    "Bishkek Distribution",
]
SKU_SEED = [
    ("LED-PNL-60", "LED Panel 60×60", "electronics"),
    ("BOX-M", "Cardboard Box (M)", "packaging"),
    ("GLV-NTR", "Nitrile Gloves", "consumables"),
    ("HLM-SFT", "Safety Helmet", "safety"),
    ("CNT-PLS", "Plastic Container", "packaging"),
    ("TPE-PCK", "Packing Tape", "consumables"),
    ("FRZ-01", "Frozen Goods", "cold"),
    ("STL-CL", "Steel Coil", "industrial"),
]

# Демо-площадка: учебная модель по открытым материалам Smart Logistic (Бишкек).
# Планировка и характеристики приняты условно, данные синтетические.
DEMO_SITE_CODE = "SL-01"

SITES_SEED = [
    (DEMO_SITE_CODE, "Smart Logistic · Бишкек", "demo", "Bishkek",
     "Демонстрационная площадка (учебная модель)", 2400),
    ("WH-03", "Eastport Cold Chain", "cold_chain", "Bishkek", "East Port Terminal", 1800),
    ("WH-05", "Westgate Robotics Hub", "robotics", "Bishkek", "300 Westgate Rd.", 2600),
]

# На демо-площадке док назначает диспетчер: симулятор не развозит машины сам
MANUAL_SITES = {DEMO_SITE_CODE}

# Допустимое ожидание на КПП: на демо-площадке короче, чтобы оповещение
# появлялось в пределах показа
WAIT_LIMIT_MIN = 20
DEMO_WAIT_LIMIT_MIN = 5

# Доки по площадкам: у каждой есть холодовой, иначе холодовой груз некуда ставить
SITE_DOCKS = {
    # шесть ворот по фасаду; два из них с холодовым режимом
    DEMO_SITE_CODE: [("Док 1", "general"), ("Док 2", "general"),
                     ("Док 3", "cold"), ("Док 4", "general"),
                     ("Док 5", "cold"), ("Док 6", "general")],
    "WH-03": [("Bay 1", "cold"), ("Bay 2", "cold"), ("Bay 3", "general"),
              ("Bay 4", "general"), ("Bay 5", "general"), ("Bay 6", "general")],
    "WH-05": [("Bay 1", "general"), ("Bay 2", "cold"), ("Bay 3", "general"),
              ("Bay 4", "general"), ("Bay 5", "general"), ("Bay 6", "cold")],
}


# --------------------------------------------------------------------------
# Инициализация мира
# --------------------------------------------------------------------------
def sync_sequence(db: Session) -> None:
    """Подтянуть счётчики кодов из базы.

    После перезапуска процесса счётчики начинаются заново и могут выдать код,
    который уже есть в базе — это ловилось как UNIQUE constraint failed.
    """
    trucks = db.scalars(select(Truck.code)).all()
    ships = db.scalars(select(Shipment.code)).all()
    truck_nums = [int(c.rsplit("-", 1)[-1]) for c in trucks
                  if c.startswith("TRK-") and c.rsplit("-", 1)[-1].isdigit()]
    ship_nums = [int(c.rsplit("-", 1)[-1]) for c in ships
                 if c.startswith("#SHP-") and c.rsplit("-", 1)[-1].isdigit()]
    if truck_nums:
        _SEQ["truck"] = max(_SEQ["truck"], max(truck_nums))
    if ship_nums:
        _SEQ["ship"] = max(_SEQ["ship"], max(ship_nums))


def ensure_world(db: Session, seed: int = 7) -> None:
    if db.scalar(select(func.count()).select_from(Site)):
        sync_sequence(db)
        return

    rng = random.Random(seed)
    db.add(SimClock(id=1, minute=float(SIM_START_MINUTE), day=1))

    # Учётные записи демо-стенда. Пароли — демонстрационные, меняются в админке.
    from ..auth import hash_password
    from ..models import User

    if not db.scalar(select(func.count()).select_from(User)):
        for username, full_name, role, password in (
            ("admin", "Администратор стенда", "admin", "Admin123!"),
            ("dispatcher", "Диспетчер смены", "dispatcher", "Dispatch123!"),
            ("viewer", "Наблюдатель", "viewer", "View123!"),
        ):
            db.add(User(username=username, full_name=full_name, role=role,
                        password_hash=hash_password(password), active=True))
    db.add_all([Sku(code=code, name=name, category=cat) for code, name, cat in SKU_SEED])
    db.flush()

    skus = list(db.scalars(select(Sku)))
    slots = L.rack_slots()

    for code, name, kind, city, address, capacity in SITES_SEED:
        # Правило площадки: на демо-площадке холодовой док закреплён за холодом,
        # на остальных — может принимать и обычный груз. Это настройка, не догма.
        cold_accepts_dry = code != DEMO_SITE_CODE
        site = Site(code=code, name=name, kind=kind, city=city, address=address,
                    capacity_pallets=capacity, cold_accepts_dry=cold_accepts_dry)
        db.add(site)
        db.flush()

        for i in range(len(L.DOCK_XS)):
            x, z = L.dock_position(i)
            plan = SITE_DOCKS.get(code) or [(f"Bay {j + 1}", "general")
                                            for j in range(len(L.DOCK_XS))]
            name, kind = plan[i % len(plan)]
            db.add(Dock(site_id=site.id, code=name, x=x, z=z,
                        status="free", kind=kind))

        per_sku = max(capacity // max(len(skus), 1), 60)
        # два SKU на площадку стартуют в дефиците — иначе страница «Товары» скучная
        deficit = {rng.randrange(len(skus)) for _ in range(2)}
        for index, sku in enumerate(skus):
            reorder = int(per_sku * 0.35)
            qty = (rng.randint(int(per_sku * 0.08), int(reorder * 0.85))
                   if index in deficit else rng.randint(int(per_sku * 0.45), int(per_sku * 0.85)))
            db.add(Inventory(site_id=site.id, sku_id=sku.id, qty=qty, reorder_level=reorder))

        for f in range(2):
            db.add(Forklift(
                site_id=site.id,
                code=f"FL-{f + 1:02d}",
                x=-10.0 + f * 20.0,
                z=22.0,
                battery=float(rng.randint(45, 98)),
            ))

        # часть паллет стоит в дворе у доков — их видно «камере» и они дают класс pallet
        yard = [(-18.0, 20.4), (-6.0, 20.4), (6.0, 20.4), (18.0, 20.4),
                (-12.0, 22.0), (12.0, 22.0)]
        for i in range(30):
            sku = skus[i % len(skus)]
            if i < len(yard):
                x, z = yard[i]
            else:
                x, z = slots[(i * 7 + site.id * 3) % len(slots)]
            db.add(Pallet(
                code=f"PLT-{site.id}{i:03d}",
                site_id=site.id,
                sku_id=sku.id,
                qty=rng.randint(20, 90),
                location="floor",
                x=x,
                z=z,
            ))

    db.commit()

    # Стартовый поток: несколько машин уже в пути, чтобы сцена не была пустой
    rng2 = random.Random(seed + 1)
    for site in db.scalars(select(Site)):
        if site.code in MANUAL_SITES:
            continue  # демо-площадку наполняем сценарием, а не случайным потоком
        for _ in range(2):
            _spawn_shipment(db, site, rng2)
    db.commit()

    # прогреваем историю: к старту демо есть доставки, события и осмысленный KPI
    warm = random.Random(seed + 7)
    for _ in range(45):
        tick(db, warm, step=1.0)

    # демо-площадку готовим сценарием: доки заняты, машина подъезжает
    clock = db.get(SimClock, 1)
    demo_site = db.scalar(select(Site).where(Site.code == DEMO_SITE_CODE))
    if clock is not None and demo_site is not None:
        start_demo_scenario(db, demo_site, clock)
        db.commit()

    # сутки истории KPI, чтобы аналитика сразу показывала графики
    if clock is not None:
        abs_now = (clock.day - 1) * 1440 + clock.minute
        for site in db.scalars(select(Site)):
            _backfill_kpi(db, site, abs_now, warm)
    db.commit()


# --------------------------------------------------------------------------
# Тик
# --------------------------------------------------------------------------
def tick(db: Session, rng: random.Random | None = None,
         step: float | None = None) -> list[str]:
    rng = rng or SIM_RNG
    step = SIM_MINUTES_PER_TICK if step is None else step

    clock = db.get(SimClock, 1)
    if clock is None:
        ensure_world(db)
        clock = db.get(SimClock, 1)
    assert clock is not None

    clock.minute += step
    while clock.minute >= 1440:
        clock.minute -= 1440
        clock.day += 1

    messages: list[str] = []
    abs_now = (clock.day - 1) * 1440 + clock.minute
    for site in db.scalars(select(Site)):
        messages.extend(_tick_site(db, site, clock, abs_now, rng, step))

    db.commit()
    return messages


def _tick_site(db: Session, site: Site, clock: SimClock, abs_now: float,
               rng: random.Random, step: float) -> list[str]:
    now = clock.minute
    msgs: list[str] = []
    sites_docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id)))
    trucks = list(db.scalars(select(Truck).where(Truck.site_id == site.id)))

    for truck in trucks:
        dock = db.get(Dock, truck.dock_id) if truck.dock_id else None

        if truck.status == "en_route":
            truck.eta_minute -= step
            truck.x = max(-62.0, L.GATE_X - max(truck.eta_minute, 0.0) * 2.6)
            truck.z = L.ROAD_Z
            truck.heading = 0.0
            if truck.eta_minute <= 0:
                truck.status = "at_gate"
                truck.x, truck.z = L.GATE_X, L.ROAD_Z - 3.0
                truck.gate_arrived_abs = abs_now
                msgs.append(_event(db, site, now, "TRUCK_GATE_ARRIVED",
                                   f"{truck.code} ({truck.carrier}) на КПП, груз: {truck.cargo}",
                                   "info"))

        elif truck.status == "at_gate":
            # если на площадке вообще нет подходящего дока — не держим машину вечно
            suitable = [d for d in sites_docks
                        if dock_fits(d, truck, site.cold_accepts_dry)]
            waited = abs_now - (truck.gate_arrived_abs or abs_now)
            if not suitable and waited > 30:
                for ship in db.scalars(select(Shipment).where(Shipment.truck_id == truck.id)):
                    db.delete(ship)
                truck.status = "exited"
                truck.exited_abs = abs_now
                truck.x = -70.0
                msgs.append(_event(
                    db, site, now, "TRUCK_UNSERVED",
                    f"{truck.code} не обслужен: на площадке нет подходящего дока "
                    f"(груз {truck.cargo})", "warn"))
                continue

            if site.code not in MANUAL_SITES:
                free = next((d for d in sites_docks
                             if d.status == "free" and dock_fits(d, truck, site.cold_accepts_dry)), None)
                if free is not None:
                    _dock_assign(db, site, truck, free, now, abs_now, "auto")

        elif truck.status == "docking":
            truck.eta_minute -= step
            if truck.eta_minute <= 0:
                truck.dock_arrived_abs = abs_now
                truck.status = "loading"
                truck.loading_started = now
                truck.loading_start_abs = abs_now
                msgs.append(_event(db, site, now, "DOCK_ARRIVED",
                                   f"{truck.code} прибыл к {dock.code if dock else 'доку'}", "info"))
                ship = db.scalar(select(Shipment).where(Shipment.truck_id == truck.id))
                truck.eta_minute = truck.loading_minutes
                if dock:
                    dock.status = "loading"
                if ship:
                    _attach_pallets(db, site, truck, ship, 0.0)
                    msgs.append(_event(db, site, now, "LOADING_STARTED",
                                       f"{ship.code}: погрузка на {dock.code if dock else '—'}", "info"))

        elif truck.status == "loading":
            truck.eta_minute -= step
            ship = db.scalar(select(Shipment).where(Shipment.truck_id == truck.id))
            total = max(truck.loading_minutes, 0.1)
            progress = min(1.0, max(0.0, 1.0 - truck.eta_minute / total))
            if ship:
                _attach_pallets(db, site, truck, ship, progress)
            if truck.eta_minute <= 0:
                truck.status = "departed"
                truck.loading_end_abs = abs_now
                truck.departed_abs = abs_now
                truck.x, truck.z = (dock.x if dock else L.GATE_X), L.DOCK_Z + L.TRUCK_PARK_OFFSET_Z
                if dock:
                    dock.status = "free"
                    truck.dock_id = None
                msgs.append(_event(db, site, now, "LOADING_FINISHED",
                                   f"{truck.code}: погрузка завершена", "ok"))
                if ship:
                    ship.status = "in_transit"
                    ship.loaded_minute = abs_now
                    ship.promised_delivery = ship.promised_delivery or (now + 60)
                    ship.planned_delivery = abs_now + rng.randint(18, 40)
                msgs.append(_event(db, site, now, "TRUCK_DEPARTED",
                                   f"{truck.code} выехал из {dock.code if dock else 'двора'}", "ok"))

        elif truck.status == "departed":
            truck.x -= 8.0 * step
            truck.z = L.ROAD_Z
            truck.heading = 180.0
            if truck.x < -55:
                for ship in db.scalars(select(Shipment).where(Shipment.truck_id == truck.id)):
                    ship.truck_id = None
                truck.status = "exited"
                truck.exited_abs = abs_now
                msgs.append(_event(db, site, now, "TRUCK_EXITED",
                                   f"{truck.code} покинул территорию", "ok"))

    # Доставки
    for ship in db.scalars(select(Shipment).where(
            Shipment.site_id == site.id, Shipment.status == "in_transit")):
        if ship.planned_delivery and abs_now >= ship.planned_delivery:
            ship.status = "delivered"
            ship.delivered_minute = abs_now
            ship.on_time = 1 if abs_now <= (ship.promised_delivery or ship.planned_delivery) else 0
            msgs.append(_event(
                db, site, now, "SHIPMENT_DELIVERED",
                f"{ship.code} доставлен {'в срок' if ship.on_time else 'с опозданием'}",
                "ok" if ship.on_time else "warn"))

    # страховка: отправка без машины не должна навсегда занимать слот очереди
    for ship in list(db.scalars(select(Shipment).where(
            Shipment.site_id == site.id, Shipment.status == "picked"))):
        if abs_now - ship.created_minute > 240:
            code = ship.code
            db.delete(ship)
            msgs.append(_event(db, site, now, "SHIPMENT_CANCELLED",
                               f"{code} отменена: машина не назначена", "warn"))

    # Новые отправки
    active = db.scalar(select(func.count()).select_from(Shipment).where(
        Shipment.site_id == site.id, Shipment.status != "delivered"))
    if site.code in MANUAL_SITES:
        # на демо-площадке поток сдержанный: новая машина только когда очередь пуста
        waiting_now = len([t for t in trucks if t.status == "at_gate"])
        if active is not None and active < 3 and waiting_now == 0 \
                and rng.random() < min(1.0, 0.05 * step):
            _spawn_shipment(db, site, rng)
    elif active is not None and active < 10 and rng.random() < min(1.0, 0.55 * step):
        _spawn_shipment(db, site, rng)

    _tick_forklifts(db, site, sites_docks, step)
    if rng.random() < min(1.0, 0.30 * step):
        _replenish_pallets(db, site, rng, now)

    _tick_inbound(db, site, abs_now, rng, step)

    # точка в историю KPI раз в 5 модельных минут
    if int(abs_now) % 5 == 0:
        _record_kpi(db, site, abs_now)

    return msgs


def _backfill_kpi(db: Session, site: Site, abs_now: float,
                  rng: random.Random, points: int = 288) -> None:
    """Правдоподобная история за сутки: без неё графики пустые."""
    capacity = max(site.capacity_pallets, 1)
    current_stock = sum(i.qty for i in db.scalars(
        select(Inventory).where(Inventory.site_id == site.id))) or int(capacity * 0.6)
    for k in range(points, 0, -1):
        moment = abs_now - k * 5
        if moment < 0:
            continue
        hour = (moment % 1440) / 60
        day_wave = math.sin((hour / 24) * 2 * math.pi - 1.6)

        on_time = 94.0 + day_wave * 3.5 + rng.uniform(-1.6, 1.6)
        dwell = 26.0 - day_wave * 5.0 + rng.uniform(-2.5, 2.5)
        # ближе к «сейчас» история подтягивается к реальному остатку
        blend = min(1.0, (points - k) / 24)
        base = capacity * (0.62 + day_wave * 0.08)
        stock = base * (1 - blend) + current_stock * blend + rng.uniform(-30, 30)
        db.add(KpiPoint(
            site_id=site.id,
            abs_minute=moment,
            on_time_pct=round(min(100.0, max(70.0, on_time)), 1),
            trucks_on_site=max(0, int(2.5 + day_wave * 2 + rng.uniform(-1, 2))),
            docks_used=max(0, min(4, int(2 + day_wave * 1.5 + rng.uniform(-1, 1)))),
            stock=int(max(0, min(capacity, stock))),
            dwell_min=round(max(5.0, dwell), 1),
            outbound=max(0, int(18 + day_wave * 8 + rng.uniform(-4, 4))),
        ))


def _spawn_inbound(db: Session, site: Site, abs_now: float,
                   rng: random.Random) -> Inbound:
    seq = (db.scalar(select(func.count()).select_from(Inbound)) or 0) + 1
    inbound = Inbound(
        code=f"#IN-{4200 + seq}",
        site_id=site.id,
        supplier=rng.choice(SUPPLIERS),
        pallets=rng.randint(6, 14),
        status="expected",
        created_abs=abs_now,
        eta_abs=abs_now + rng.randint(10, 40),
    )
    db.add(inbound)
    return inbound


def _tick_inbound(db: Session, site: Site, abs_now: float,
                  rng: random.Random, step: float) -> None:
    """Поступления: ожидание → разгрузка у свободного дока → размещение."""
    rows = list(db.scalars(select(Inbound).where(
        Inbound.site_id == site.id, Inbound.status != "done")))
    docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id)))

    for inbound in rows:
        if inbound.status == "expected":
            if abs_now >= inbound.eta_abs:
                inbound.status = "arrived"
                inbound.arrived_abs = abs_now
                _event(db, site, abs_now % 1440, "INBOUND_ARRIVED",
                       f"{inbound.code} ({inbound.supplier}) прибыл", "info")

        elif inbound.status == "arrived":
            # живая очередь важнее плановой приёмки: не занимаем док,
            # если машина уже ждёт назначения
            waiting = db.scalar(select(func.count()).select_from(Truck).where(
                Truck.site_id == site.id, Truck.status == "at_gate")) or 0
            free = None if waiting else next((d for d in docks if d.status == "free"), None)
            if free is not None:
                free.status = "docking"
                inbound.dock_id = free.id
                inbound.status = "unloading"
                inbound.unloading_abs = abs_now
                _event(db, site, abs_now % 1440, "INBOUND_UNLOADING",
                       f"{inbound.code} разгружается на {free.code}", "info")

        elif inbound.status == "unloading":
            elapsed = abs_now - (inbound.unloading_abs or abs_now)
            if elapsed >= max(3.0, inbound.pallets * 0.6):
                complete_inbound(db, site, inbound, abs_now, rng)

    active = len(rows)
    if active < 2 and rng.random() < min(1.0, 0.12 * step):
        _spawn_inbound(db, site, abs_now, rng)


def complete_inbound(db: Session, site: Site, inbound: Inbound, abs_now: float,
                     rng: random.Random) -> int:
    """Завершает приёмку: освобождает док, создаёт паллеты, пишет событие."""
    dock = db.get(Dock, inbound.dock_id) if inbound.dock_id else None
    if dock is not None:
        dock.status = "free"

    skus = list(db.scalars(select(Sku)))
    slots = L.rack_slots()
    created = 0
    for _ in range(min(inbound.pallets, 5)):
        seq = (db.scalar(select(func.count()).select_from(Pallet)) or 0) + 1
        sku = rng.choice(skus)
        x, z = rng.choice(slots)
        db.add(Pallet(code=f"PLT-{site.id}{seq:03d}", site_id=site.id,
                      sku_id=sku.id, qty=rng.randint(20, 90),
                      location="floor", x=x, z=z, created_abs=abs_now))
        inv = db.scalar(select(Inventory).where(
            Inventory.site_id == site.id, Inventory.sku_id == sku.id))
        if inv is not None:
            inv.qty = min(inv.qty + 15, int(site.capacity_pallets * 0.12))
        created += 1

    inbound.status = "done"
    inbound.done_abs = abs_now
    inbound.dock_id = None
    _event(db, site, abs_now % 1440, "INBOUND_DONE",
           f"{inbound.code}: размещено {inbound.pallets} паллет", "ok")
    return created


def _record_kpi(db: Session, site: Site, abs_now: float) -> None:
    shipments = list(db.scalars(select(Shipment).where(Shipment.site_id == site.id)))
    delivered = [s for s in shipments if s.status == "delivered" and s.on_time is not None][-40:]
    finished = list(db.scalars(select(Shipment).where(
        Shipment.site_id == site.id,
        Shipment.loaded_minute.is_not(None),
    ).order_by(Shipment.id.desc()).limit(40)))

    # нет завершённых операций — не пишем точку, чтобы не выдумывать значения
    if not delivered and not finished:
        return

    on_time = (sum(s.on_time or 0 for s in delivered) / len(delivered) * 100) if delivered else 0.0
    docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id)))
    trucks = list(db.scalars(select(Truck).where(Truck.site_id == site.id)))
    inventory = list(db.scalars(select(Inventory).where(Inventory.site_id == site.id)))

    if finished:
        dwell = sum((s.loaded_minute or 0) - s.created_minute for s in finished) / len(finished)
    else:
        previous = db.scalar(select(KpiPoint).where(KpiPoint.site_id == site.id)
                             .order_by(KpiPoint.abs_minute.desc()))
        dwell = previous.dwell_min if previous else 0.0

    db.add(KpiPoint(
        site_id=site.id,
        abs_minute=abs_now,
        on_time_pct=round(on_time, 1),
        trucks_on_site=len([t for t in trucks if t.status in ("at_gate", "docking", "loading")]),
        docks_used=len([d for d in docks if d.status != "free"]),
        stock=sum(i.qty for i in inventory),
        dwell_min=round(dwell, 1),
        outbound=len([s for s in shipments if s.loaded_minute and s.loaded_minute >= abs_now - 1440]),
    ))


def _attach_pallets(db: Session, site: Site, truck: Truck, ship: Shipment,
                    progress: float) -> None:
    """Паллеты переезжают в грузовик по мере готовности погрузки."""
    loaded = db.scalar(select(func.count()).select_from(Pallet).where(
        Pallet.truck_id == truck.id, Pallet.location == "truck")) or 0
    need = max(0, int(round(ship.pallets * progress)) - loaded)
    if need <= 0:
        return
    free = list(db.scalars(select(Pallet).where(
        Pallet.site_id == site.id, Pallet.location == "floor").limit(need)))
    for pallet in free:
        pallet.location = "truck"
        pallet.truck_id = truck.id
        pallet.x, pallet.z = truck.x, truck.z
        inv = db.scalar(select(Inventory).where(
            Inventory.site_id == site.id, Inventory.sku_id == pallet.sku_id))
        if inv is not None:
            inv.qty = max(0, inv.qty - pallet.qty // 10)

    # все паллеты в машине — отправка переходит в статус «погружен»
    total_loaded = db.scalar(select(func.count()).select_from(Pallet).where(
        Pallet.truck_id == truck.id, Pallet.location == "truck")) or 0
    if total_loaded >= ship.pallets and ship.status == "picked":
        ship.status = "loaded"


def _replenish_pallets(db: Session, site: Site, rng: random.Random,
                       now: float, target: int = 28) -> None:
    """Пополнение пола склада: приёмка новых паллет (put-away).

    Держим запас в пределах вместимости площадки: иначе KPI «ёмкость»
    уползает за 100 % и карточка площадки врёт.
    """
    floor_count = db.scalar(select(func.count()).select_from(Pallet).where(
        Pallet.site_id == site.id, Pallet.location == "floor")) or 0
    if floor_count >= target:
        return

    inventory = list(db.scalars(select(Inventory).where(Inventory.site_id == site.id)))
    total_stock = sum(i.qty for i in inventory)
    if total_stock >= site.capacity_pallets * 0.92:
        return

    slots = L.rack_slots()
    skus = list(db.scalars(select(Sku)))
    clock = db.get(SimClock, 1)
    abs_minute = (clock.day - 1) * 1440 + now if clock else now
    per_sku_cap = max(int(site.capacity_pallets * 0.98 / max(len(skus), 1)), 60)
    added = 0
    for _ in range(min(target - floor_count, 2)):
        seq = (db.scalar(select(func.count()).select_from(Pallet)) or 0) + 1
        sku = rng.choice(skus)
        x, z = rng.choice(slots)
        db.add(Pallet(
            code=f"PLT-{site.id}{seq:03d}",
            site_id=site.id,
            sku_id=sku.id,
            qty=rng.randint(20, 90),
            location="floor",
            x=x,
            z=z,
            created_abs=abs_minute,
        ))
        added += 1
        inv = db.scalar(select(Inventory).where(
            Inventory.site_id == site.id, Inventory.sku_id == sku.id))
        if inv is not None:
            inv.qty = min(inv.qty + 6, per_sku_cap)
    if added:
        _event(db, site, now, "PUTAWAY", f"Приёмка паллет: {added}", "info")


def reset_world(db: Session, seed: int = 7) -> None:
    """Полный сброс мира с фиксированным seed — сценарий воспроизводится."""
    from ..models import (Dock, EventLog, Forklift, Inbound, Inventory, KpiPoint,
                          Pallet, Shipment, SimClock, Site, Sku, Truck)

    SIM_RNG.seed(seed)
    reset_sequence()
    for model in (Inbound, KpiPoint, EventLog, Pallet, Shipment, Truck, Dock,
                  Inventory, Forklift, Sku, Site, SimClock):
        db.execute(model.__table__.delete())
    db.commit()

    ensure_world(db, seed=seed)
    clock = db.get(SimClock, 1)
    site = db.scalar(select(Site).where(Site.code == DEMO_SITE_CODE))
    if site is not None and clock is not None:
        start_demo_scenario(db, site, clock)
    db.commit()


def start_demo_scenario(db: Session, site: Site, clock: SimClock) -> None:
    """Готовит площадку к показу: доки заняты, одна машина подъезжает.

    Сценарий: три «фоновых» машины занимают универсальные доки, четвёртая
    машина с обычным грузом подъезжает к КПП через 2 минуты и ждёт назначения.
    Холодовой док при этом свободен, но не подходит — это и есть решение
    диспетчера, которое показываем.
    """
    from ..models import Dock, Shipment, Truck

    abs_now = (clock.day - 1) * 1440 + clock.minute

    for truck in db.scalars(select(Truck).where(Truck.site_id == site.id)):
        db.delete(truck)
    for shipment in db.scalars(select(Shipment).where(Shipment.site_id == site.id)):
        db.delete(shipment)
    for dock in db.scalars(select(Dock).where(Dock.site_id == site.id)):
        dock.status = "free"
    db.flush()

    docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id).order_by(Dock.id)))
    dry_docks = [d for d in docks if d.kind == "general"]

    partners = ["Smart Logistic", "Bishkek Retail", "Ala-Too Market"]
    carriers = ["CargoVista", "Bluepeak", "Nordline"]

    for index, dock in enumerate(dry_docks):
        truck = Truck(
            code=f"TRK-{900 + index}", carrier=carriers[index % len(carriers)],
            site_id=site.id, dock_id=dock.id, status="loading", cargo="dry",
            loading_minutes=90.0, eta_minute=[90.0, 80.0, 70.0, 10.0][index],
            x=dock.x, z=dock.z + L.TRUCK_PARK_OFFSET_Z,
            gate_arrived_abs=abs_now - 40,
            dock_assigned_abs=abs_now - 36,
            dock_arrived_abs=abs_now - 34,
            loading_start_abs=abs_now - 4,
        )
        db.add(truck)
        db.flush()
        dock.status = "loading"
        db.add(Shipment(
            code=f"#SHP-{900 + index}", site_id=site.id, truck_id=truck.id,
            counterparty=partners[index % len(partners)], status="picked",
            pallets=3, created_minute=abs_now - 45,
            promised_delivery=abs_now + 90, planned_delivery=0.0,
        ))

    # машина, которая подъедет к КПП через две минуты и встанет в очередь
    demo_truck = Truck(
        code="TRK-950", carrier="CargoVista", site_id=site.id, status="en_route",
        cargo="dry", eta_minute=2.0, x=-60.0, z=L.ROAD_Z, loading_minutes=6.0,
    )
    db.add(demo_truck)
    db.flush()
    db.add(Shipment(
        code="#SHP-950", site_id=site.id, truck_id=demo_truck.id,
        counterparty="Smart Logistic", status="picked", pallets=3,
        created_minute=abs_now, promised_delivery=abs_now + 120,
        planned_delivery=0.0,
    ))


def dock_fits(dock: Dock, truck: Truck, cold_accepts_dry: bool = True) -> bool:
    """Подходит ли док под груз машины.

    Правило площадки: холодовой груз — только в холодовой док. Обратное
    (может ли холодовой док принимать обычный груз) — настройка площадки
    `cold_accepts_dry`, а не универсальное утверждение.
    """
    if truck.cargo == "cold":
        return dock.kind == "cold"
    if dock.kind == "cold":
        return cold_accepts_dry
    return True


def dock_reason(dock: Dock, truck: Truck, cold_accepts_dry: bool = True) -> str:
    """Почему док нельзя назначить этой машине (или пустая строка)."""
    if dock.status != "free":
        return "занят" if dock.status != "loading" else "идёт погрузка"
    if not dock_fits(dock, truck, cold_accepts_dry):
        if dock.kind == "cold":
            return "только для холодового груза (правило площадки)"
        return "нет холодового режима"
    return ""


def _dock_assign(db: Session, site: Site, truck: Truck, dock: Dock,
                 now: float, abs_now: float, by: str) -> None:
    """Единая точка назначения дока: и авто, и ручное назначение диспетчером."""
    dock.status = "docking"
    truck.dock_id = dock.id
    truck.status = "docking"
    truck.eta_minute = 2.0
    truck.dock_assigned_abs = abs_now
    truck.x, truck.z = L.truck_dock_position(dock.x)
    _event(db, site, now, "DOCK_ASSIGNED",
           f"{truck.code} → {dock.code}" + (" (диспетчер)" if by == "manual" else ""),
           "info")


def _spawn_shipment(db: Session, site: Site, rng: random.Random) -> Shipment:
    clock = db.get(SimClock, 1)
    # абсолютные минуты от начала симуляции: не ломаются при переходе через полночь
    abs_now = ((clock.day - 1) * 1440 + clock.minute) if clock else 0.0
    code = next_code("ship")

    truck = Truck(
        code=next_code("truck"),
        carrier=rng.choice(CARRIERS),
        site_id=site.id,
        status="en_route",
        eta_minute=float(rng.randint(6, 18)),
        x=-60.0,
        z=L.ROAD_Z,
        cargo="cold" if rng.random() < 0.25 else "dry",
    )
    db.add(truck)
    db.flush()

    ship = Shipment(
        code=code,
        site_id=site.id,
        truck_id=truck.id,
        counterparty=rng.choice(PARTNERS),
        status="picked",
        pallets=rng.randint(2, 5),
        created_minute=abs_now,
        promised_delivery=abs_now + (rng.randint(140, 200) if rng.random() < 0.88
                                     else rng.randint(45, 70)),
        planned_delivery=0.0,
    )
    db.add(ship)
    truck.loading_minutes = 4.0 + ship.pallets * 1.2
    return ship


def _tick_forklifts(db: Session, site: Site, docks: list[Dock], step: float) -> None:
    docks_with_truck = {
        t.dock_id: t for t in db.scalars(select(Truck).where(
            Truck.site_id == site.id, Truck.status.in_(("docking", "loading"))))
        if t.dock_id
    }
    forklifts = list(db.scalars(select(Forklift).where(Forklift.site_id == site.id)))

    for i, fl in enumerate(forklifts):
        if fl.battery <= 15:
            fl.status = "charging"
            fl.target_x, fl.target_z = 26.0, 8.0
            fl.battery = min(100.0, fl.battery + 0.15 * step)
        else:
            busy = [d for d in docks if d.id in docks_with_truck]
            if busy:
                dock = busy[i % len(busy)]
                fl.status = "loading"
                fl.target_x, fl.target_z = dock.x, dock.z + 2.0
                fl.battery -= 0.05 * step
            else:
                fl.status = "idle"
                fl.target_x = -14.0 + i * 22.0
                fl.target_z = 23.0

        dx, dz = fl.target_x - fl.x, fl.target_z - fl.z
        dist = (dx * dx + dz * dz) ** 0.5
        speed = 0.9 * step
        if dist > 0.05:
            fl.x += dx / dist * min(speed, dist)
            fl.z += dz / dist * min(speed, dist)
            fl.heading = (dx / dist) * 90.0


def _event(db: Session, site: Site, minute: float, type_: str,
           message: str, severity: str) -> str:
    clock = db.get(SimClock, 1)
    abs_minute = ((clock.day - 1) * 1440 + minute) if clock else minute
    db.add(EventLog(site_id=site.id, minute=minute, abs_minute=abs_minute,
                    type=type_, message=message, severity=severity))
    return message


# --------------------------------------------------------------------------
# Снимок состояния для API и 3D-сцены
# --------------------------------------------------------------------------
def _hhmm(minute: float) -> str:
    total = int(round(minute)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def snapshot(db: Session, site_code: str | None = None) -> dict:
    clock = db.get(SimClock, 1) or SimClock(id=1, minute=0.0, day=1)

    # если площадку запросили явно — не подменяем её первой попавшейся
    if site_code:
        site = db.scalar(select(Site).where(Site.code == site_code))
        if site is None:
            return {"error": "site not found", "site_code": site_code}
    else:
        site = db.scalar(select(Site).order_by(Site.id))

    if site is None:
        return {"error": "no sites"}

    docks = list(db.scalars(select(Dock).where(Dock.site_id == site.id).order_by(Dock.id)))
    # уехавшие машины остаются в базе ради метрик, но в сцену не попадают
    trucks = list(db.scalars(select(Truck).where(
        Truck.site_id == site.id, Truck.status != "exited")))
    forklifts = list(db.scalars(select(Forklift).where(Forklift.site_id == site.id)))
    pallets = list(db.scalars(select(Pallet).where(
        Pallet.site_id == site.id, Pallet.location == "floor").limit(80)))
    inventory = list(db.scalars(select(Inventory).where(Inventory.site_id == site.id)))
    skus = {s.id: s for s in db.scalars(select(Sku))}

    shipments = list(db.scalars(
        select(Shipment).where(Shipment.site_id == site.id).order_by(Shipment.id.desc()).limit(8)))

    # On-time считаем по последним 40 доставкам, иначе выборка из 8 штук врёт
    delivered = list(db.scalars(select(Shipment.on_time).where(
        Shipment.site_id == site.id,
        Shipment.status == "delivered",
        Shipment.on_time.is_not(None),
    ).order_by(Shipment.id.desc()).limit(40)))
    on_time = (sum(delivered) / len(delivered) * 100) if delivered else None

    dock_by_id = {d.id: d for d in docks}
    abs_now = (clock.day - 1) * 1440 + clock.minute
    trucks_on_site = [t for t in trucks if t.status in ("at_gate", "docking", "loading")]
    stock = sum(i.qty for i in inventory)

    day_start = (clock.day - 1) * 1440
    loaded_today = db.scalar(select(func.count()).select_from(EventLog).where(
        EventLog.site_id == site.id,
        EventLog.type == "LOADING_STARTED",
        EventLog.abs_minute >= day_start,
    )) or 0

    cv_events_today = db.scalar(select(func.count()).select_from(EventLog).where(
        EventLog.site_id == site.id,
        EventLog.type.like("CV_%"),
        EventLog.abs_minute >= day_start,
    )) or 0

    putaways_today = db.scalar(select(func.count()).select_from(Pallet).where(
        Pallet.site_id == site.id,
        Pallet.created_abs >= day_start,
        Pallet.created_abs > 0,
    )) or 0

    events = list(db.scalars(select(EventLog).where(EventLog.site_id == site.id)
                             .order_by(EventLog.id.desc()).limit(12)))

    # «Цикл погрузки»: от создания отправки до окончания погрузки.
    # Если завершённых погрузок нет — значения нет, а не ноль.
    finished = list(db.scalars(select(Shipment).where(
        Shipment.site_id == site.id,
        Shipment.loaded_minute.is_not(None),
    ).order_by(Shipment.id.desc()).limit(40)))
    avg_dwell = (sum((s.loaded_minute or 0) - s.created_minute for s in finished)
                 / len(finished)) if finished else None

    # Метрики рейса считаем по завершённым рейсам (машина покинула территорию)
    trips = list(db.scalars(select(Truck).where(
        Truck.site_id == site.id, Truck.status == "exited",
        Truck.exited_abs.is_not(None)).order_by(Truck.id.desc()).limit(50)))

    def _avg(values: list[float]) -> float:
        return round(sum(values) / len(values), 1) if values else 0.0

    queue_avg = _avg([t.dock_arrived_abs - t.gate_arrived_abs for t in trips
                      if t.dock_arrived_abs and t.gate_arrived_abs])
    dock_avg = _avg([t.departed_abs - t.dock_arrived_abs for t in trips
                     if t.departed_abs and t.dock_arrived_abs])
    site_avg = _avg([t.exited_abs - t.gate_arrived_abs for t in trips
                     if t.exited_abs and t.gate_arrived_abs])

    waiting = [t for t in trucks if t.status == "at_gate"]

    return {
        "site": {
            "code": site.code,
            "name": site.name,
            "kind": site.kind,
            "city": site.city,
            "address": site.address,
            "capacity": site.capacity_pallets,
            "cold_accepts_dry": bool(site.cold_accepts_dry),
        },
        "clock": {
            "minute": round(clock.minute, 2),
            "day": clock.day,
            "time": _hhmm(clock.minute),
        },
        "kpi": {
            "on_time_pct": round(on_time, 1) if on_time is not None else None,
            "on_time_sample": len(delivered),
            "dwell_sample": len(finished),
            "trucks_on_site": len(trucks_on_site),
            "trucks_total": len(trucks),
            "docks_used": sum(1 for d in docks if d.status != "free"),
            "docks_total": len(docks),
            "stock_on_hand": stock,
            "capacity_pct": round(stock / max(site.capacity_pallets, 1) * 100, 1),
            "outbound_today": loaded_today,
            "putaways_today": putaways_today,
            "cv_events_today": cv_events_today,
            "avg_dwell_min": round(avg_dwell, 1) if avg_dwell is not None else None,
            "queue_avg_min": queue_avg,
            "dock_avg_min": dock_avg,
            "site_avg_min": site_avg,
            "queue_now": len(waiting),
        },
        "docks": [
            {
                "code": d.code,
                "x": d.x,
                "z": d.z,
                "status": d.status,
                "kind": d.kind,
                "truck": next((t.code for t in trucks if t.dock_id == d.id), None),
            }
            for d in docks
        ],
        "queue": [
            {
                "code": t.code,
                "carrier": t.carrier,
                "cargo": t.cargo,
                "gate_arrived": _hhmm((t.gate_arrived_abs or 0) % 1440),
                "waiting_min": round(abs_now - (t.gate_arrived_abs or abs_now), 1),
                "shipment": next((s.code for s in db.scalars(select(Shipment).where(
                    Shipment.truck_id == t.id))), None),
            }
            for t in waiting
        ],
        "trucks": [
            {
                "code": t.code,
                "carrier": t.carrier,
                "status": t.status,
                "x": round(t.x, 2),
                "z": round(t.z, 2),
                "heading": round(t.heading, 1),
                "dock": dock_by_id[t.dock_id].code if t.dock_id in dock_by_id else None,
            }
            for t in trucks
        ],
        "forklifts": [
            {
                "code": f.code,
                "status": f.status,
                "x": round(f.x, 2),
                "z": round(f.z, 2),
                "heading": round(f.heading, 1),
                "battery": round(f.battery, 1),
            }
            for f in forklifts
        ],
        "pallets": [
            {"code": p.code, "x": round(p.x, 2), "z": round(p.z, 2),
             "sku": skus[p.sku_id].code if p.sku_id in skus else ""}
            for p in pallets
        ],
        "inventory": [
            {
                "code": skus[i.sku_id].code if i.sku_id in skus else "",
                "name": skus[i.sku_id].name if i.sku_id in skus else "",
                "qty": i.qty,
                "status": "Low stock" if i.qty <= i.reorder_level else "In stock",
            }
            for i in inventory
        ],
        "shipments": [
            {
                "code": s.code,
                "status": s.status,
                "counterparty": s.counterparty,
                "pallets": s.pallets,
                "promised": _hhmm(s.promised_delivery) if s.promised_delivery else None,
                "planned": _hhmm(s.planned_delivery) if s.planned_delivery else None,
                "on_time": s.on_time,
                "created": _hhmm(s.created_minute),
            }
            for s in shipments
        ],
        "events": [
            {"time": _hhmm(e.minute), "type": e.type, "message": e.message,
             "severity": e.severity}
            for e in events
        ],
        "layout": L.layout_payload(),
        "server_time": datetime.now().isoformat(timespec="seconds"),
    }
