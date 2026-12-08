"""Точка входа: API + WebSocket + цикл симуляции."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .api.actions import router as actions_router
from .api.alerts import router as alerts_router
from .api.auth import router as auth_router
from .api.ml import ensure_ml_seed, files_router as ml_files_router
from .api.ml import router as ml_router
from .api.cv import router as cv_router
from .api.export import router as export_router
from .api.dataset import router as dataset_router
from .api.demo import STATE as DEMO_STATE
from .api.demo import router as demo_router
from .api.pages import router as pages_router
from .api.routes import router
from .config import TICK_SECONDS
from .db import SessionLocal, init_db
from .models import Site
from .sim import engine

log = logging.getLogger("waretwin")


class Hub:
    """Рассылка снимков состояния всем подключённым клиентам."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self.lock:
            self.clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self.lock:
            self.clients.discard(ws)

    async def broadcast(self, payload: dict) -> None:
        async with self.lock:
            clients = list(self.clients)
        dead = []
        for ws in clients:
            try:
                await ws.send_json(payload)
            except Exception:  # noqa: BLE001 — клиент мог отвалиться
                dead.append(ws)
        if dead:
            async with self.lock:
                for ws in dead:
                    self.clients.discard(ws)


hub = Hub()


def _warm_detector() -> None:
    """Загружает веса YOLO заранее, чтобы первый кадр не ждал импорта torch."""
    from .cv import detector

    model = detector.get_model()
    log.info("cv warmup: %s", "модель загружена" if model else "весов нет")


def _tick() -> None:
    db = SessionLocal()
    try:
        engine.tick(db)
    finally:
        db.close()


def _all_states() -> dict:
    db = SessionLocal()
    try:
        codes = [s.code for s in db.scalars(select(Site).order_by(Site.id))]
        return {code: engine.snapshot(db, code) for code in codes}
    finally:
        db.close()


async def simulation_loop() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        if DEMO_STATE.paused:
            continue
        try:
            await asyncio.to_thread(_tick)
            states = await asyncio.to_thread(_all_states)
            await hub.broadcast({"type": "tick", "states": states})
        except Exception:  # noqa: BLE001 — цикл не должен умирать
            log.exception("tick failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        engine.ensure_world(db)
        ensure_ml_seed(db)
    finally:
        db.close()

    task = asyncio.create_task(simulation_loop())
    log.info("simulation loop started (tick=%ss)", TICK_SECONDS)

    # прогреваем детектор в фоне: первый вызов /api/cv/detect не должен
    # подвешивать API на импорт torch
    async def warmup_cv() -> None:
        try:
            await asyncio.to_thread(_warm_detector)
        except Exception:  # noqa: BLE001
            log.exception("cv warmup failed")

    warmup = asyncio.create_task(warmup_cv())

    try:
        yield
    finally:
        warmup.cancel()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="WareTwin", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(dataset_router)
app.include_router(cv_router)
app.include_router(pages_router)
app.include_router(alerts_router)
app.include_router(actions_router)
app.include_router(export_router)
app.include_router(demo_router)
app.include_router(auth_router)
app.include_router(ml_router)
app.include_router(ml_files_router)


@app.get("/")
def root() -> dict:
    return {"service": "WareTwin", "docs": "/docs", "ws": "/ws"}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        try:
            await ws.send_json({"type": "init", "states": await asyncio.to_thread(_all_states)})
        except Exception:  # noqa: BLE001 — клиент мог отключиться до отправки
            return
        while True:
            await ws.receive_text()  # ping/pong от клиента
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(ws)
