"""HTTP API машинного зрения: кадр → детекции → подтверждённые события склада."""
from __future__ import annotations

import base64

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..cv import detector
from ..cv import zones as zone_math
from ..cv.tracker import EventGate
from ..cv.tracks import IoUTracker
from ..db import get_db
from ..models import Dock, EventLog, SimClock, Site

router = APIRouter(prefix="/api/cv", tags=["cv"])

# одно событие на пару «объект + док» не чаще раза в 90 секунд
gate = EventGate(confirm_frames=3, window_seconds=20.0, cooldown_seconds=90.0)

# треки живут между кадрами: свой трекер на каждую площадку
_trackers: dict[str, IoUTracker] = {}


def tracker_for(site_code: str) -> IoUTracker:
    if site_code not in _trackers:
        _trackers[site_code] = IoUTracker(iou_threshold=0.3, max_age=8.0,
                                          min_hits=2, dwell_seconds=120.0)
    return _trackers[site_code]


def _decode(data_url: str) -> bytes | None:
    if not data_url.startswith("data:image"):
        return None
    try:
        return base64.b64decode(data_url.split(",", 1)[1])
    except Exception:  # noqa: BLE001
        return None


@router.get("/status")
def status(db: Session = Depends(get_db)) -> dict:
    from ..models import ModelVersion

    path = detector.model_path()
    active = db.scalar(select(ModelVersion).where(ModelVersion.promoted.is_(True)))
    from_registry, label = detector.active_from_registry()
    return {
        "model": str(path),
        "ready": detector.get_model() is not None,
        "source": "registry" if from_registry is not None else "default",
        "version": active.version if active else "",
        "version_name": active.name if active else "",
        "map50": active.map50 if active else None,
        "label": label,
    }


@router.post("/detect")
def detect(payload: dict = Body(...), db: Session = Depends(get_db)) -> dict:
    raw = _decode(str(payload.get("image", "")))
    if raw is None:
        return {"error": "ожидается data:image/... base64"}

    detections = detector.detect(raw)
    response: dict = {"detections": detections, "hits": [], "events": []}

    pose = payload.get("pose")
    if not pose or not detections:
        return response

    site_code = str(payload.get("site", "WH-01"))
    site = db.scalar(select(Site).where(Site.code == site_code))
    if site is None:
        return response

    camera = zone_math.Camera(
        pose["position"], pose["target"], pose["fov"],
        pose.get("width", 1280), pose.get("height", 720),
    )
    docks = [{"code": d.code, "x": d.x, "z": d.z}
             for d in db.scalars(select(Dock).where(Dock.site_id == site.id))]
    polygons = zone_math.dock_zones(docks, camera)
    hits = zone_math.match_detections(detections, polygons)

    # событие станет «настоящим» только после нескольких кадров подряд
    confirmed = gate.observe(site_code, hits)
    confirmed_ids = {id(hit) for hit in confirmed}
    for hit in hits:
        hit["confirmed"] = id(hit) in confirmed_ids

    # треки: те же объекты между кадрами + события входа/выхода/простоя
    tracker = tracker_for(site_code)
    _, track_events = tracker.update(detections, polygons, zone_math.zone_of_point)
    response["tracks"] = tracker.snapshot()

    if confirmed or track_events:
        clock = db.get(SimClock, 1)
        minute = clock.minute if clock else 0.0
        abs_minute = ((clock.day - 1) * 1440 + minute) if clock else minute

        for hit in confirmed:
            message = f"CV: {hit['name']} в зоне {hit['dock']} ({hit['conf']:.2f})"
            db.add(EventLog(site_id=site.id, minute=minute, abs_minute=abs_minute,
                            type="CV_DETECTION", message=message, severity="info"))
            response["events"].append(message)

        for event in track_events:
            db.add(EventLog(site_id=site.id, minute=minute, abs_minute=abs_minute,
                            type=event.event_type, message=event.as_message(),
                            severity=event.severity))
            response["events"].append(event.as_message())

        db.commit()

    response["hits"] = hits
    return response
