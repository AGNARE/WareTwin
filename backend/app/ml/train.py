"""Реальное обучение YOLO на размеченных кадрах.

Пайплайн: выгрузка датасета в формат YOLO → обучение через ultralytics →
метрики по классам → запись результата в запуск.

Если ultralytics или torch недоступны, вызывающий код откатывается на
демонстрационный расчёт — запуск помечается `demo = True`.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import Annotation, Dataset, DatasetImage, TrainingRun

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "uploads" / "ml" / "train"


class TrainError(RuntimeError):
    """Ошибка, которую можно показать пользователю."""


def build_yolo_dataset(db: Session, run: TrainingRun) -> tuple[Path, int, list[str]]:
    """Собрать каталог в формате YOLO: images/, labels/, data.yaml."""
    dataset = db.get(Dataset, run.dataset_id)
    if dataset is None:
        raise TrainError("датасет не найден")

    classes = [c.strip() for c in (dataset.classes or "").split(",") if c.strip()]
    if not classes:
        raise TrainError("в датасете не объявлены классы")

    images = list(db.scalars(select(DatasetImage).where(
        DatasetImage.dataset_id == dataset.id)))
    labeled = []
    for image in images:
        count = db.scalar(select(Annotation).where(Annotation.image_id == image.id).limit(1))
        if count:
            labeled.append(image)

    if len(labeled) < 2:
        raise TrainError("для обучения нужно минимум два размеченных кадра")

    target = WORK / f"run{run.id}"
    if target.exists():
        shutil.rmtree(target)
    (target / "images").mkdir(parents=True)
    (target / "labels").mkdir(parents=True)

    index = {name: i for i, name in enumerate(classes)}
    exported = 0

    # YOLO ищет метки рядом с картинками по правилу images/ -> labels/,
    # поэтому структура должна быть строго images/train и labels/train.
    for split in ("train", "val"):
        (target / "images" / split).mkdir(parents=True, exist_ok=True)
        (target / "labels" / split).mkdir(parents=True, exist_ok=True)

    collected: list[tuple[Path, list[str]]] = []
    for image in labeled:
        source = ROOT / image.path
        if not source.exists():
            continue

        lines = []
        for ann in db.scalars(select(Annotation).where(Annotation.image_id == image.id)):
            label = ann.label.strip()
            if label not in index:
                continue
            cx = ann.x + ann.w / 2
            cy = ann.y + ann.h / 2
            lines.append(f"{index[label]} {cx:.6f} {cy:.6f} {ann.w:.6f} {ann.h:.6f}")

        if not lines:
            continue
        collected.append((source, lines))
        exported += 1

    if exported < 2:
        raise TrainError("после проверки разметки осталось меньше двух кадров")

    import random as _random
    rnd = _random.Random(run.id)
    order = list(range(len(collected)))
    rnd.shuffle(order)

    use_val = exported >= 5
    val_count = max(1, int(round(exported * 0.2))) if use_val else 0
    val_ids = set(order[:val_count]) if use_val else set()

    for position, (source, lines) in enumerate(collected):
        split = "val" if position in val_ids else "train"
        name = f"{position}{source.suffix.lower()}"
        shutil.copyfile(source, target / "images" / split / name)
        (target / "labels" / split / f"{position}.txt").write_text(
            "\n".join(lines), encoding="utf-8")

    train_path = str((target / "images" / "train").resolve())
    val_path = str((target / "images" / "val" if use_val else target / "images" / "train").resolve())

    yaml = target / "data.yaml"
    names = "\n".join(f"  {i}: {name}" for i, name in enumerate(classes))
    yaml.write_text(
        f"path: {target.resolve()}\n"
        f"train: {train_path}\n"
        f"val: {val_path}\n"
        f"nc: {len(classes)}\n"
        f"names:\n{names}\n",
        encoding="utf-8",
    )
    return yaml, exported, classes


def _find_base_weights() -> str:
    """Дообучаем нашу модель, если она есть; иначе берём стандартные веса."""
    candidates = [
        ROOT / "runs" / "waretwin-synth" / "weights" / "best.pt",
        ROOT / "runs" / "detect" / "runs" / "waretwin-synth" / "weights" / "best.pt",
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return "yolo11n.pt"


def execute(run_id: int) -> None:
    """Обучение в фоне: обновляет строку запуска по ходу."""
    db = SessionLocal()
    try:
        run = db.get(TrainingRun, run_id)
        if run is None:
            return

        def save(**fields) -> None:
            for key, value in fields.items():
                setattr(run, key, value)
            db.commit()

        def append_log(text: str) -> None:
            stamp = time.strftime("%H:%M:%S")
            run.log = ((run.log or "") + f"\n{stamp} {text}")[-1900:]
            db.commit()

        try:
            from ultralytics import YOLO
        except Exception as exc:  # noqa: BLE001
            raise TrainError(f"ultralytics недоступен: {exc}") from exc

        save(status="running", stage="выгрузка датасета", progress=3)
        yaml_path, images_count, classes = build_yolo_dataset(db, run)
        append_log(f"датасет выгружен: {images_count} кадров, классов {len(classes)}")

        save(progress=8, stage="загрузка весов")
        base = _find_base_weights()
        append_log(f"стартовые веса: {Path(base).name}")
        model = YOLO(base)

        total = max(1, run.epochs)

        def on_epoch(trainer) -> None:
            epoch = int(getattr(trainer, "epoch", 0)) + 1
            progress = 10 + 80 * min(1.0, epoch / total)
            try:
                save(progress=round(progress, 1), stage=f"обучение: эпоха {epoch} из {total}")
            except Exception:  # noqa: BLE001
                db.rollback()

        model.add_callback("on_train_epoch_end", on_epoch)

        save(progress=10, stage="обучение")
        project = WORK / f"run{run.id}"
        result = model.train(
            data=str(yaml_path),
            epochs=total,
            imgsz=run.imgsz,
            project=str(project),
            name="train",
            exist_ok=True,
            verbose=False,
            plots=False,
            val=True,
            device="cpu",
        )

        save(progress=92, stage="валидация", status="running")

        # метрики берём из отдельного прогона валидации: он честнее, чем
        # последняя эпоха обучения, и даёт цифры по классам
        by_class: dict[str, float] = {}
        map50 = map50_95 = precision = recall = 0.0
        engine_note = "val"
        try:
            val = model.val(data=str(yaml_path), verbose=False, plots=False, device="cpu")
            map50 = float(getattr(val.box, "map50", 0) or 0)
            map50_95 = float(getattr(val.box, "map", 0) or 0)
            precision = float(getattr(val.box, "mp", 0) or 0)
            recall = float(getattr(val.box, "mr", 0) or 0)
            names = getattr(val, "names", {}) or {}
            raw_maps = getattr(val.box, "maps", None)
            maps = list(raw_maps) if raw_maps is not None else []
            for index, name in names.items():
                if index < len(maps):
                    by_class[str(name)] = round(float(maps[index]), 3)
        except Exception as exc:  # noqa: BLE001
            engine_note = "train"
            append_log(f"валидация не удалась, берём метрики обучения: {exc}")
            metrics = getattr(result, "results_dict", {}) or {}
            map50 = float(metrics.get("metrics/mAP50(B)") or 0)
            map50_95 = float(metrics.get("metrics/mAP50-95(B)") or 0)
            precision = float(metrics.get("metrics/precision(B)") or 0)
            recall = float(metrics.get("metrics/recall(B)") or 0)

        weights = project / "train" / "weights" / "best.pt"

        curve = []
        results_csv = project / "train" / "results.csv"
        if results_csv.exists():
            import csv
            with results_csv.open(encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    try:
                        curve.append({
                            "epoch": int(float(row.get("epoch") or 0)),
                            "map50": round(float(row.get("metrics/mAP50(B)") or 0), 3),
                            "box": round(float(row.get("train/box_loss") or 0), 3),
                        })
                    except (TypeError, ValueError):
                        continue

        payload = {
            "map50": round(map50, 3),
            "map50_95": round(map50_95, 3),
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "by_class": by_class,
            "images": images_count,
            "weights": str(weights.relative_to(ROOT)) if weights.exists() else "",
            "engine": f"ultralytics ({engine_note})",
            "curve": curve,
        }

        save(status="done", progress=100, stage="готово",
             metrics=json.dumps(payload, ensure_ascii=False),
             finished_abs=time.time(), demo=False)
        append_log(f"обучение завершено: mAP@0.5 = {payload['map50']}")

    except TrainError as exc:
        db.rollback()
        run = db.get(TrainingRun, run_id)
        if run is not None:
            run.status = "failed"
            run.stage = "ошибка"
            run.log = ((run.log or "") + f"\nошибка: {exc}")[-1900:]
            db.commit()
    except Exception as exc:  # noqa: BLE001 — задача не должна валить процесс
        db.rollback()
        run = db.get(TrainingRun, run_id)
        if run is not None:
            run.status = "failed"
            run.stage = "ошибка обучения"
            run.log = ((run.log or "") + f"\nисключение: {exc}")[-1900:]
            db.commit()
    finally:
        db.close()
