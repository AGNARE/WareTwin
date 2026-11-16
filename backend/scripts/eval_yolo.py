"""Валидация обученного детектора и сбор метрик для отчёта.

Запуск (из backend/):
    python scripts/eval_yolo.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dataset" / "yolo" / "data.yaml"

CANDIDATES = [
    ROOT / "runs" / "waretwin-synth" / "weights" / "best.pt",
    ROOT / "runs" / "detect" / "runs" / "waretwin-synth" / "weights" / "best.pt",
]


def find_weights() -> Path:
    for candidate in CANDIDATES:
        if candidate.exists():
            return candidate
    found = sorted(ROOT.glob("runs/**/waretwin-synth/weights/best.pt"))
    if found:
        return found[0]
    raise SystemExit("не нашёл best.pt — сначала обучи модель")


def main() -> None:
    from ultralytics import YOLO

    weights = find_weights()
    model = YOLO(str(weights))
    metrics = model.val(data=str(DATA), split="val", imgsz=448, verbose=False)

    names = model.names
    per_class = {}
    for index, name in names.items():
        per_class[name] = {
            "precision": round(float(metrics.box.p[index]), 3),
            "recall": round(float(metrics.box.r[index]), 3),
            "mAP50": round(float(metrics.box.ap50[index]), 3),
            "mAP50-95": round(float(metrics.box.ap[index]), 3),
        }

    val_images = len(list((ROOT / "dataset" / "yolo" / "images" / "val").glob("*.png")))

    summary = {
        "weights": str(weights),
        "images": val_images,
        "mAP50": round(float(metrics.box.map50), 3),
        "mAP50-95": round(float(metrics.box.map), 3),
        "per_class": per_class,
    }

    out = ROOT / "runs" / "metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nсохранено: {out}")


if __name__ == "__main__":
    main()
