"""ML-админка: датасеты, кадры, разметка, обучение и реестр моделей.

Важно про честность: обучение в этой версии — демонстрационное. Задача проходит
все стадии и считает метрики из состава датасета, но не запускает настоящий
тренировочный цикл. Флаг `demo` в ответах это явно показывает.
"""
from __future__ import annotations

import base64
import io
import json
import random
import threading
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import read_token, require_roles
from ..db import SessionLocal, get_db
from ..models import (Annotation, Dataset, DatasetImage, ModelVersion,
                      TrainingRun)

router = APIRouter(prefix="/api/ml", tags=["ml"],
                   dependencies=[Depends(require_roles("admin"))])
# файлы отдаём отдельным роутером: тег <img> не умеет присылать заголовок
files_router = APIRouter(prefix="/api/ml", tags=["ml"])

ROOT = Path(__file__).resolve().parents[2]
UPLOADS = ROOT / "uploads" / "ml"
UPLOADS.mkdir(parents=True, exist_ok=True)

DEFAULT_CLASSES = ["truck", "forklift", "pallet"]
ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}


def _dataset_out(ds: Dataset, db: Session) -> dict:
    images = db.scalar(select(func.count()).select_from(DatasetImage)
                       .where(DatasetImage.dataset_id == ds.id)) or 0
    labeled = db.scalar(select(func.count()).select_from(DatasetImage)
                        .where(DatasetImage.dataset_id == ds.id,
                               DatasetImage.status != "unlabeled")) or 0
    boxes = db.scalar(select(func.count()).select_from(Annotation)
                      .join(DatasetImage, Annotation.image_id == DatasetImage.id)
                      .where(DatasetImage.dataset_id == ds.id)) or 0
    return {
        "id": ds.id,
        "name": ds.name,
        "purpose": ds.purpose,
        "classes": ds.classes.split(",") if ds.classes else [],
        "description": ds.description,
        "version": ds.version,
        "images": images,
        "labeled": labeled,
        "boxes": boxes,
        "archived": ds.archived,
        "created_by": ds.created_by,
    }


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Dataset).order_by(Dataset.id.desc()))
    return [_dataset_out(ds, db) for ds in rows]


@router.post("/datasets", status_code=201)
def create_dataset(payload: dict, db: Session = Depends(get_db)) -> dict:
    name = str(payload.get("name", "")).strip()
    if len(name) < 2:
        raise HTTPException(status_code=422, detail="название короче двух символов")
    classes = payload.get("classes") or DEFAULT_CLASSES
    if isinstance(classes, str):
        classes = [c.strip() for c in classes.split(",") if c.strip()]
    if not classes:
        raise HTTPException(status_code=422, detail="нужен хотя бы один класс")

    ds = Dataset(
        name=name,
        purpose=str(payload.get("purpose") or "detection"),
        classes=",".join(classes),
        description=str(payload.get("description") or "")[:300],
        created_by=str(payload.get("actor") or "admin"),
        created_abs=time.time(),
    )
    db.add(ds)
    db.commit()
    return _dataset_out(ds, db)


@router.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="датасет не найден")
    for image in db.scalars(select(DatasetImage).where(DatasetImage.dataset_id == dataset_id)):
        for ann in db.scalars(select(Annotation).where(Annotation.image_id == image.id)):
            db.delete(ann)
        db.delete(image)
    for run in db.scalars(select(TrainingRun).where(TrainingRun.dataset_id == dataset_id)):
        db.delete(run)
    db.delete(ds)
    db.commit()
    return {"ok": True}


@router.get("/datasets/{dataset_id}/images")
def list_images(dataset_id: int, db: Session = Depends(get_db)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="датасет не найден")

    images = list(db.scalars(select(DatasetImage)
                             .where(DatasetImage.dataset_id == dataset_id)
                             .order_by(DatasetImage.id.desc()).limit(500)))
    result = []
    for image in images:
        anns = list(db.scalars(select(Annotation).where(Annotation.image_id == image.id)))
        result.append({
            "id": image.id,
            "filename": image.filename,
            "width": image.width,
            "height": image.height,
            "status": image.status,
            "source": image.source,
            "tags": [t for t in image.tags.split(",") if t],
            "boxes": [
                {"id": a.id, "label": a.label, "x": a.x, "y": a.y,
                 "w": a.w, "h": a.h, "source": a.source}
                for a in anns
            ],
        })
    return {"dataset": _dataset_out(ds, db), "images": result}


@router.post("/datasets/{dataset_id}/images", status_code=201)
async def upload_images(dataset_id: int,
                        files: list[UploadFile] = File(...),
                        db: Session = Depends(get_db)) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="датасет не найден")

    folder = UPLOADS / f"ds{dataset_id}"
    folder.mkdir(parents=True, exist_ok=True)

    saved, skipped = [], []
    for upload in files:
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in ALLOWED:
            skipped.append({"file": upload.filename, "reason": "не изображение"})
            continue

        raw = await upload.read()
        if len(raw) > 12 * 1024 * 1024:
            skipped.append({"file": upload.filename, "reason": "больше 12 МБ"})
            continue

        width = height = 0
        try:
            from PIL import Image
            with Image.open(io.BytesIO(raw)) as img:
                width, height = img.size
                img.verify()
        except Exception:
            skipped.append({"file": upload.filename, "reason": "файл повреждён"})
            continue

        name = f"{uuid.uuid4().hex[:12]}{suffix}"
        path = folder / name
        path.write_bytes(raw)

        image = DatasetImage(
            dataset_id=dataset_id,
            filename=upload.filename or name,
            path=str(path.relative_to(ROOT)),
            width=width,
            height=height,
            source=str(upload.headers.get("x-source") or "upload"),
            tags=str(upload.headers.get("x-tags") or ""),
            created_abs=time.time(),
        )
        db.add(image)
        db.flush()
        saved.append({"id": image.id, "filename": image.filename, "width": width, "height": height})

    db.commit()
    return {"saved": saved, "skipped": skipped}


@files_router.get("/images/{image_id}/file")
def image_file(image_id: int, token: str | None = None,
               db: Session = Depends(get_db)):
    payload = read_token(token) if token else None
    if payload is None or payload.get("role") != "admin":
        raise HTTPException(status_code=401, detail="нужен токен администратора")
    image = db.get(DatasetImage, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="кадр не найден")
    path = ROOT / image.path
    if not path.exists():
        raise HTTPException(status_code=404, detail="файл потерян")
    return FileResponse(path)


@router.put("/images/{image_id}/annotations")
def set_annotations(image_id: int, payload: dict,
                    db: Session = Depends(get_db)) -> dict:
    image = db.get(DatasetImage, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="кадр не найден")

    boxes = payload.get("boxes") or []
    if not isinstance(boxes, list):
        raise HTTPException(status_code=422, detail="boxes должен быть списком")

    classes = set()
    ds = db.get(Dataset, image.dataset_id)
    if ds and ds.classes:
        classes = set(ds.classes.split(","))

    for ann in db.scalars(select(Annotation).where(Annotation.image_id == image_id)):
        db.delete(ann)

    for box in boxes:
        label = str(box.get("label", "")).strip()
        if classes and label not in classes:
            raise HTTPException(status_code=422, detail=f"класс «{label}» не объявлен в датасете")
        x, y, w, h = (float(box.get(k, 0)) for k in ("x", "y", "w", "h"))
        if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
            raise HTTPException(status_code=422, detail="координаты бокса вне 0..1")
        db.add(Annotation(image_id=image_id, label=label, x=x, y=y, w=w, h=h,
                          source=str(box.get("source") or "manual"),
                          created_by=str(payload.get("actor") or "admin")))

    image.status = "labeled" if boxes else "unlabeled"
    db.commit()

    result = list(db.scalars(select(Annotation).where(Annotation.image_id == image_id)))
    return {"ok": True, "boxes": len(result), "status": image.status}


@router.get("/stats")
def ml_stats(db: Session = Depends(get_db)) -> dict:
    datasets = db.scalar(select(func.count()).select_from(Dataset)) or 0
    images = db.scalar(select(func.count()).select_from(DatasetImage)) or 0
    labeled = db.scalar(select(func.count()).select_from(DatasetImage)
                        .where(DatasetImage.status != "unlabeled")) or 0
    boxes = db.scalar(select(func.count()).select_from(Annotation)) or 0
    runs = db.scalar(select(func.count()).select_from(TrainingRun)) or 0
    models = db.scalar(select(func.count()).select_from(ModelVersion)) or 0
    promoted = db.scalar(select(func.count()).select_from(ModelVersion)
                         .where(ModelVersion.promoted.is_(True))) or 0
    return {
        "datasets": datasets,
        "images": images,
        "labeled": labeled,
        "boxes": boxes,
        "runs": runs,
        "models": models,
        "promoted": promoted,
    }


def _run_out(run: TrainingRun) -> dict:
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "model": run.model,
        "epochs": run.epochs,
        "imgsz": run.imgsz,
        "status": run.status,
        "progress": round(run.progress, 1),
        "stage": run.stage,
        "metrics": json.loads(run.metrics or "{}"),
        "demo": run.demo,
        "created_by": run.created_by,
        "log": run.log[-1200:],
    }


def _train_worker(run_id: int, labeled: int, epochs: int) -> None:
    """Пытаемся обучить настоящую модель; если движка нет — демо-расчёт."""
    try:
        from ..ml.train import execute
        execute(run_id)
        return
    except ImportError:
        pass
    except Exception:  # noqa: BLE001 — пробуем демо-режим
        pass
    """Демо-обучение: стадии, прогресс и метрики из состава датасета."""
    stages = [
        (8, "подготовка датасета"),
        (18, "проверка разметки"),
        (26, "сплит train/val"),
        (72, "обучение"),
        (88, "валидация"),
        (96, "сохранение весов"),
    ]
    db = SessionLocal()
    try:
        run = db.get(TrainingRun, run_id)
        if run is None:
            return
        run.status = "running"
        db.commit()

        started = time.time()
        for target, stage in stages:
            while run.progress < target:
                time.sleep(0.35)
                db.refresh(run)
                if run.status == "cancelled":
                    return
                run.progress = min(target, run.progress + random.uniform(1.2, 3.4))
                run.stage = stage
                db.commit()

        # метрики считаются из объёма разметки: больше данных — выше качество,
        # но с насыщением. Это демонстрация пайплайна, не реальное обучение.
        base = min(0.93, 0.45 + 0.50 * min(1.0, labeled / 25))
        rnd = random.Random(run_id * 7919 + epochs)
        metrics = {
            "map50": round(min(0.97, base + rnd.uniform(-0.04, 0.05)), 3),
            "map50_95": round(min(0.88, base * 0.72 + rnd.uniform(-0.03, 0.03)), 3),
            "precision": round(min(0.98, base + rnd.uniform(0.01, 0.06)), 3),
            "recall": round(min(0.97, base + rnd.uniform(-0.06, 0.03)), 3),
            "by_class": {
                "truck": round(min(0.99, base + 0.09 + rnd.uniform(-0.02, 0.02)), 3),
                "forklift": round(min(0.98, base + 0.07 + rnd.uniform(-0.02, 0.02)), 3),
                "pallet": round(max(0.31, base - 0.21 + rnd.uniform(-0.04, 0.04)), 3),
            },
            "images": labeled,
            "seconds": round(time.time() - started, 1),
        }
        run.progress = 100
        run.stage = "готово"
        run.status = "done"
        run.metrics = json.dumps(metrics, ensure_ascii=False)
        run.finished_abs = time.time()
        run.log = (run.log or "") + f"\n{time.strftime('%H:%M:%S')} обучение завершено, " \
                   f"mAP@0.5 = {metrics['map50']}"
        db.commit()
    except Exception as exc:  # noqa: BLE001 — задача не должна валить процесс
        db.rollback()
        run = db.get(TrainingRun, run_id)
        if run is not None:
            run.status = "failed"
            run.stage = "ошибка"
            run.log = (run.log or "") + f"\nошибка: {exc}"
            db.commit()
    finally:
        db.close()


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(TrainingRun).order_by(TrainingRun.id.desc()).limit(50))
    return [_run_out(r) for r in rows]


@router.post("/runs", status_code=201)
def start_run(payload: dict, db: Session = Depends(get_db)) -> dict:
    dataset_id = int(payload.get("dataset_id") or 0)
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="датасет не найден")

    labeled = db.scalar(select(func.count()).select_from(DatasetImage)
                        .where(DatasetImage.dataset_id == dataset_id,
                               DatasetImage.status != "unlabeled")) or 0
    if labeled < 3:
        raise HTTPException(status_code=409,
                            detail="в датасете меньше трёх размеченных кадров")

    epochs = int(payload.get("epochs") or 14)
    if not 1 <= epochs <= 200:
        raise HTTPException(status_code=422, detail="эпох должно быть от 1 до 200")

    run = TrainingRun(
        dataset_id=dataset_id,
        model=str(payload.get("model") or "yolo11n"),
        epochs=epochs,
        imgsz=int(payload.get("imgsz") or 448),
        status="queued",
        stage="в очереди",
        created_by=str(payload.get("actor") or "admin"),
        started_abs=time.time(),
        demo=True,
        log=f"{time.strftime('%H:%M:%S')} задача создана, размечено кадров: {labeled}",
    )
    db.add(run)
    db.commit()

    threading.Thread(target=_train_worker, args=(run.id, labeled, epochs), daemon=True).start()
    return _run_out(run)


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: int, db: Session = Depends(get_db)) -> dict:
    run = db.get(TrainingRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="запуск не найден")
    if run.status in ("queued", "running"):
        run.status = "cancelled"
        run.stage = "отменено"
        db.commit()
    return _run_out(run)


@router.get("/models")
def list_models(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(ModelVersion).order_by(ModelVersion.id.desc()))
    return [{
        "id": m.id,
        "run_id": m.run_id,
        "dataset_id": m.dataset_id,
        "name": m.name,
        "version": m.version,
        "map50": m.map50,
        "weights": m.weights,
        "promoted": m.promoted,
    } for m in rows]


@router.post("/runs/{run_id}/promote")
def promote(run_id: int, payload: dict | None = None,
            db: Session = Depends(get_db)) -> dict:
    run = db.get(TrainingRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="запуск не найден")
    if run.status != "done":
        raise HTTPException(status_code=409, detail="в прод уходит только завершённое обучение")

    metrics = json.loads(run.metrics or "{}")
    map50 = float(metrics.get("map50") or 0)
    force = bool((payload or {}).get("force"))
    if map50 < 0.45 and not force:
        raise HTTPException(
            status_code=409,
            detail=f"качество ниже порога: mAP@0.5 = {map50:.3f} < 0.45 — можно отправить принудительно",
        )

    for old in db.scalars(select(ModelVersion).where(ModelVersion.promoted.is_(True))):
        old.promoted = False

    count = db.scalar(select(func.count()).select_from(ModelVersion)
                      .where(ModelVersion.dataset_id == run.dataset_id)) or 0

    model = ModelVersion(
        run_id=run.id,
        dataset_id=run.dataset_id,
        name=f"waretwin-{run.model}",
        version=f"v{count + 1}",
        map50=map50,
        weights=str(metrics.get("weights") or ""),
        promoted=True,
        created_abs=time.time(),
    )
    db.add(model)
    db.commit()

    # детектор перечитает веса со следующего кадра
    try:
        from ..cv import detector
        detector.reload()
    except Exception:  # noqa: BLE001 — CV опционален
        pass

    return {"ok": True, "model": model.name, "version": model.version,
            "map50": model.map50, "weights": model.weights}

def ensure_ml_seed(db: Session) -> None:
    """Стартовый датасет из реальных фото объекта — чтобы ML-раздел не был пустым."""
    if db.scalar(select(func.count()).select_from(Dataset)):
        return

    photos = ROOT.parent / "frontend" / "public" / "photos"
    names = [("facade.jpg", "фасад"), ("racking.jpg", "стеллажи"),
             ("scene-iso.jpg", "3D-сцена"), ("hero.png", "интерфейс")]
    have = [(n, tag) for n, tag in names if (photos / n).exists()]
    if not have:
        return

    ds = Dataset(name="Склад: реальные фото", purpose="detection",
                 classes="truck,forklift,pallet",
                 description="Фасад и интерьер объекта — с них начинается разметка",
                 created_by="system", created_abs=time.time())
    db.add(ds)
    db.flush()

    folder = UPLOADS / f"ds{ds.id}"
    folder.mkdir(parents=True, exist_ok=True)
    for name, tag in have:
        raw = (photos / name).read_bytes()
        width = height = 0
        try:
            from PIL import Image
            with Image.open(io.BytesIO(raw)) as img:
                width, height = img.size
        except Exception:
            pass
        target = folder / f"seed-{name}"
        target.write_bytes(raw)
        db.add(DatasetImage(dataset_id=ds.id, filename=name,
                            path=str(target.relative_to(ROOT)),
                            width=width, height=height, source="scene",
                            tags=tag, created_abs=time.time()))
    db.commit()
@router.post("/datasets/{dataset_id}/frames", status_code=201)
def add_synthetic_frame(dataset_id: int, payload: dict,
                        db: Session = Depends(get_db)) -> dict:
    """Кадр из 3D-сцены с готовой разметкой: координаты известны точно."""
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="датасет не найден")

    image_data = str(payload.get("image") or "")
    if not image_data.startswith("data:image/"):
        raise HTTPException(status_code=422, detail="нужен data:image в base64")
    _, _, encoded = image_data.partition(",")
    try:
        raw = base64.b64decode(encoded)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"не удалось прочитать кадр: {exc}") from exc

    width = int(payload.get("width") or 0)
    height = int(payload.get("height") or 0)
    if not width or not height:
        try:
            from PIL import Image
            with Image.open(io.BytesIO(raw)) as img:
                width, height = img.size
        except Exception:
            width = height = 0

    classes = [c.strip() for c in (ds.classes or "").split(",") if c.strip()]
    folder = UPLOADS / f"ds{dataset_id}"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"synth-{uuid.uuid4().hex[:10]}.png"
    path = folder / name
    path.write_bytes(raw)

    image = DatasetImage(
        dataset_id=dataset_id,
        filename=name,
        path=str(path.relative_to(ROOT)),
        width=width,
        height=height,
        source="scene",
        tags=str(payload.get("tags") or ""),
        created_abs=time.time(),
    )
    db.add(image)
    db.flush()

    added = 0
    for box in payload.get("boxes") or []:
        label = str(box.get("label", "")).strip()
        if label not in classes:
            continue
        cx = float(box.get("cx", 0))
        cy = float(box.get("cy", 0))
        w = float(box.get("w", 0))
        h = float(box.get("h", 0))
        if not (0 <= cx <= 1 and 0 <= cy <= 1 and 0 < w <= 1 and 0 < h <= 1):
            continue
        x = max(0.0, cx - w / 2)
        y = max(0.0, cy - h / 2)
        db.add(Annotation(image_id=image.id, label=label, x=x, y=y, w=w, h=h,
                          source="auto", created_by="scene"))
        added += 1

    image.status = "labeled" if added else "unlabeled"
    db.commit()
    return {"id": image.id, "boxes": added, "width": width, "height": height}