"""Приём синтетических кадров и авторазметки для обучения детектора.

Кадры генерирует браузер (страница /?capture=1): он рендерит 3D-сцену
с случайного ракурса и проецирует известные мировые координаты объектов
в пиксели. Разметка получается бесплатно — в этом и смысл синтетики.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

from fastapi import APIRouter, Body

router = APIRouter(prefix="/api/dataset", tags=["dataset"])

ROOT = Path(__file__).resolve().parents[2] / "dataset"
IMAGES = ROOT / "images"
LABELS = ROOT / "labels"
META = ROOT / "meta.jsonl"

# Порядок классов = индексы в YOLO-разметке
CLASSES = ["pallet", "forklift", "truck"]


@router.post("/frame")
def save_frame(payload: dict = Body(...)) -> dict:
    image = str(payload.get("image", ""))
    if not image.startswith("data:image"):
        return {"error": "ожидается data:image/... base64"}

    labels = payload.get("labels", []) or []
    meta = payload.get("meta", {}) or {}

    IMAGES.mkdir(parents=True, exist_ok=True)
    LABELS.mkdir(parents=True, exist_ok=True)

    index = len(list(IMAGES.glob("*.png")))
    stem = f"frame_{index:06d}"

    raw = base64.b64decode(image.split(",", 1)[1])
    IMAGES.joinpath(f"{stem}.png").write_bytes(raw)

    lines = [
        f"{int(l['cls'])} {float(l['cx']):.6f} {float(l['cy']):.6f} "
        f"{float(l['w']):.6f} {float(l['h']):.6f}"
        for l in labels
    ]
    LABELS.joinpath(f"{stem}.txt").write_text("\n".join(lines), encoding="utf-8")

    with META.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"frame": stem, "instances": len(lines), **meta},
                           ensure_ascii=False) + "\n")

    return {"frame": stem, "instances": len(lines), "total": index + 1}


@router.get("/stats")
def stats() -> dict:
    images = list(IMAGES.glob("*.png")) if IMAGES.exists() else []
    per_class = {name: 0 for name in CLASSES}
    for label_file in (LABELS.glob("*.txt") if LABELS.exists() else []):
        for line in label_file.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if parts and parts[0].isdigit():
                index = int(parts[0])
                if 0 <= index < len(CLASSES):
                    per_class[CLASSES[index]] += 1
    return {
        "images": len(images),
        "instances": sum(per_class.values()),
        "per_class": per_class,
        "classes": CLASSES,
    }


@router.post("/reset")
def reset() -> dict:
    for folder in (IMAGES, LABELS):
        if folder.exists():
            for item in folder.glob("*"):
                item.unlink()
    if META.exists():
        META.unlink()
    return {"status": "cleared"}
