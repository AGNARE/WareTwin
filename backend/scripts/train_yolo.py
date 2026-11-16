"""Обучение детектора на синтетических кадрах.

Два профиля:

    python scripts/train_yolo.py --fast      # ~6–8 минут на CPU, хватает для демо
    python scripts/train_yolo.py             # полноценный прогон (~25–40 минут)

Полный профиль даёт заметно лучший mAP, но для проверки пайплайна
и защиты проекта достаточно быстрого.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dataset" / "yolo" / "data.yaml"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true",
                        help="короткий режим: 6 эпох, 320px, половина выборки")
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--imgsz", type=int, default=None)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--fraction", type=float, default=None,
                        help="доля train-выборки (0..1)")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--name", default="waretwin-synth")
    args = parser.parse_args()

    if args.fast:
        epochs = args.epochs or 6
        imgsz = args.imgsz or 320
        fraction = args.fraction if args.fraction is not None else 0.5
        patience = 4
    else:
        epochs = args.epochs or 20
        imgsz = args.imgsz or 448
        fraction = args.fraction if args.fraction is not None else 0.5
        patience = 8

    if not DATA.exists():
        raise SystemExit("нет data.yaml — сначала запусти scripts/prepare_dataset.py")

    from ultralytics import YOLO  # импорт тяжёлый, поэтому внутри main

    model = YOLO(args.model)
    results = model.train(
        data=str(DATA),
        epochs=epochs,
        imgsz=imgsz,
        batch=args.batch,
        fraction=fraction,
        device=args.device,
        project=str(ROOT / "runs"),
        name=args.name,
        patience=patience,
        workers=2,
        exist_ok=True,
        verbose=True,
    )
    print("обучение завершено:", results.save_dir)
    print("веса:", Path(results.save_dir) / "weights" / "best.pt")


if __name__ == "__main__":
    main()
