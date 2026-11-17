"""Управление демонстрацией: старт, пауза, детерминированный сброс.

Сценарий должен воспроизводиться: фиксированный seed, фиксированная
последовательность тиков и заранее подготовленная машина на подъезде.
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import require_roles
from ..db import get_db
from ..sim import engine

router = APIRouter(prefix="/api/demo", tags=["demo"],
                   dependencies=[Depends(require_roles("admin"))])


@dataclass
class DemoState:
    started: bool = True
    paused: bool = False
    seed: int = 7


STATE = DemoState()


@router.get("/state")
def state() -> dict:
    return {
        "site": engine.DEMO_SITE_CODE,
        "started": STATE.started,
        "paused": STATE.paused,
        "seed": STATE.seed,
    }


@router.post("/start")
def start() -> dict:
    STATE.started = True
    STATE.paused = False
    return {"ok": True, "paused": STATE.paused}


@router.post("/pause")
def pause() -> dict:
    STATE.paused = True
    return {"ok": True, "paused": STATE.paused}


@router.post("/reset")
def reset(db: Session = Depends(get_db)) -> dict:
    """Полный сброс мира к исходному состоянию демо-сценария."""
    STATE.started = True
    STATE.paused = False
    engine.reset_world(db, seed=STATE.seed)
    return {"ok": True, "site": engine.DEMO_SITE_CODE, "seed": STATE.seed}
