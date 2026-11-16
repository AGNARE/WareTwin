"""Детектор объектов на кадре (YOLO). Импорт модели ленивый: приложение
должно подниматься и без установленного ultralytics — CV-модуль опционален.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = [
    ROOT / "runs" / "waretwin-synth" / "weights" / "best.pt",
    ROOT / "runs" / "detect" / "runs" / "waretwin-synth" / "weights" / "best.pt",
]

_model = None
_model_path: Path | None = None


def model_path() -> Path:
    env = os.getenv("WARETWIN_MODEL")
    if env:
        return Path(env)

    for candidate in CANDIDATES:
        if candidate.exists():
            return candidate

    # на случай, если ultralytics сложил веса в нестандартное место
    for candidate in sorted(ROOT.glob("runs/**/waretwin-synth/weights/best.pt")):
        return candidate

    return CANDIDATES[0]


def get_model():
    """Ленивая загрузка весов. None — если модель ещё не обучена."""
    global _model, _model_path
    path = model_path()
    if _model is not None and _model_path == path:
        return _model
    if not path.exists():
        return None

    from ultralytics import YOLO  # тяжёлый импорт только по требованию

    _model = YOLO(str(path))
    _model_path = path
    return _model


def detect(image_bytes: bytes, conf: float = 0.35) -> list[dict]:
    model = get_model()
    if model is None:
        return []

    from PIL import Image

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    results = model.predict(image, conf=conf, verbose=False)
    names = model.names

    detections: list[dict] = []
    for result in results:
        for box in result.boxes:
            x0, y0, x1, y1 = (float(v) for v in box.xyxy[0].tolist())
            cls = int(box.cls[0].item())
            detections.append({
                "cls": cls,
                "name": names.get(cls, str(cls)),
                "conf": round(float(box.conf[0].item()), 3),
                "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
            })
    return detections
