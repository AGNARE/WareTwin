"""Разбиение синтетического датасета на train/val и подготовка data.yaml для YOLO.

Запуск:
    python scripts/prepare_dataset.py            # из backend/
"""
from __future__ import annotations

import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "dataset"
RAW_IMAGES = ROOT / "images"
RAW_LABELS = ROOT / "labels"
OUT = ROOT / "yolo"

CLASSES = ["pallet", "forklift", "truck"]


def main(val_share: float = 0.15, seed: int = 11) -> None:
    if not RAW_IMAGES.exists():
        raise SystemExit("нет images/ — сначала сгенерируй кадры на /?capture=1")

    stems = sorted(p.stem for p in RAW_IMAGES.glob("*.png"))
    if not stems:
        raise SystemExit("датасет пуст")

    for split in ("train", "val"):
        for kind in ("images", "labels"):
            folder = OUT / kind / split
            if folder.exists():
                shutil.rmtree(folder)
            folder.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    rng.shuffle(stems)
    split_at = max(1, int(len(stems) * (1 - val_share)))
    train, val = stems[:split_at], stems[split_at:]

    for split, items in (("train", train), ("val", val)):
        for stem in items:
            shutil.copy2(RAW_IMAGES / f"{stem}.png", OUT / "images" / split / f"{stem}.png")
            label = RAW_LABELS / f"{stem}.txt"
            shutil.copy2(label, OUT / "labels" / split / f"{stem}.txt")

    yaml = OUT / "data.yaml"
    names = "\n".join(f"  {i}: {name}" for i, name in enumerate(CLASSES))
    yaml.write_text(
        f"path: {OUT.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        f"nc: {len(CLASSES)}\n"
        f"names:\n{names}\n",
        encoding="utf-8",
    )

    print(f"готово: train={len(train)}, val={len(val)}, classes={CLASSES}")
    print(f"конфиг: {yaml}")


if __name__ == "__main__":
    main()
