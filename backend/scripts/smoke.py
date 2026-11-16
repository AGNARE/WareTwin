"""Дымовой прогон симулятора без HTTP: 240 тиков и печать состояния."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func, select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Pallet, Shipment, Truck  # noqa: E402
from app.sim import engine  # noqa: E402


def main(ticks: int = 240) -> None:
    init_db()
    db = SessionLocal()
    engine.ensure_world(db)
    rng = random.Random(42)
    for _ in range(ticks):
        engine.tick(db, rng, step=1.0)

    snap = engine.snapshot(db, "WH-01")
    print(json.dumps({k: snap[k] for k in ("clock", "kpi")}, ensure_ascii=False, indent=1))
    print("trucks:", [(t["code"], t["status"], t["x"], t["z"]) for t in snap["trucks"]])
    print("docks:", [(d["code"], d["status"], d["truck"]) for d in snap["docks"]])
    print("shipments:", [(s["code"], s["status"], s["on_time"], s["planned"])
                         for s in snap["shipments"][:5]])
    print("events:", [e["message"] for e in snap["events"][:5]])
    print("inventory:", [(i["name"], i["qty"], i["status"]) for i in snap["inventory"][:3]])
    print("forklifts:", [(f["code"], f["status"], f["x"], f["z"]) for f in snap["forklifts"]])
    print("rows:", db.scalar(select(func.count()).select_from(Truck)),
          db.scalar(select(func.count()).select_from(Shipment)),
          db.scalar(select(func.count()).select_from(Pallet)))
    db.close()


if __name__ == "__main__":
    main()
