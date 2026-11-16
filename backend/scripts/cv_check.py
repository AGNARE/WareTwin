"""Проверка CV-модуля: взять синтетический кадр и спросить детектор.

Если в dataset/meta.jsonl сохранилась поза камеры, она отправляется вместе
с кадром — тогда дополнительно проверяются зоны доков и появляются события.

Запуск (из backend/, при поднятом API):
    python scripts/cv_check.py [путь_к_png]
"""
from __future__ import annotations

import base64
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "dataset" / "images"
META = ROOT / "dataset" / "meta.jsonl"
API = "http://127.0.0.1:8077/api/cv/detect"


def load_meta() -> dict[str, dict]:
    if not META.exists():
        return {}
    result: dict[str, dict] = {}
    for line in META.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        result[record.get("frame", "")] = record
    return result


def main() -> None:
    if len(sys.argv) > 1:
        image_path = Path(sys.argv[1])
    else:
        candidates = sorted(IMAGES.glob("*.png"))
        if not candidates:
            raise SystemExit("нет кадров в dataset/images — сгенерируй на /?capture=1")
        image_path = candidates[0]

    meta = load_meta().get(image_path.stem, {})
    payload = {
        "image": "data:image/png;base64," + base64.b64encode(image_path.read_bytes()).decode(),
        "site": meta.get("site", "WH-01"),
    }
    if meta.get("pose") and meta.get("size"):
        payload["pose"] = {**meta["pose"], **meta["size"]}

    request = urllib.request.Request(
        API,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = json.loads(response.read())

    detections = data.get("detections", [])
    print(f"кадр: {image_path.name}")
    print(f"детекций: {len(detections)}")
    for detection in detections:
        print(f"  {detection['name']:<9} conf={detection['conf']:<5} bbox={detection['bbox']}")

    hits = data.get("hits", [])
    print(f"в зонах доков: {len(hits)}")
    for hit in hits:
        print(f"  {hit['name']} -> {hit['dock']} ({hit['conf']})")

    events = data.get("events", [])
    if events:
        print("новые события:")
        for event in events:
            print(f"  {event}")


if __name__ == "__main__":
    main()
