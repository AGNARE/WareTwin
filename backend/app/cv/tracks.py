"""Трекер объектов: превращает поток детекций в устойчивые треки с ID.

Зачем: детекция отвечает «в кадре есть фура», трек — «это та же фура, что была
кадром раньше, она стоит в зоне Bay 2 уже пять минут». Только на треках можно
считать реальные события: вход в зону, выход, простой.

Алгоритм сознательно простой (IoU + жадное сопоставление, без Hungarian):
на 3–8 объектах в кадре этого достаточно, а зависимостей не добавляет.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

Box = list[float]

_ids = itertools.count(1)


def iou(a: Box, b: Box) -> float:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    inter_x0 = max(ax0, bx0)
    inter_y0 = max(ay0, by0)
    inter_x1 = min(ax1, bx1)
    inter_y1 = min(ay1, by1)
    if inter_x1 <= inter_x0 or inter_y1 <= inter_y0:
        return 0.0
    inter = (inter_x1 - inter_x0) * (inter_y1 - inter_y0)
    area_a = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
    area_b = max(0.0, bx1 - bx0) * max(0.0, by1 - by0)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    id: int
    name: str
    bbox: Box
    zone: str | None = None
    hits: int = 1
    first_seen: float = 0.0
    last_seen: float = 0.0
    zone_since: float = 0.0
    reported_enter: bool = False
    reported_dwell: bool = False

    @property
    def age(self) -> float:
        return self.last_seen - self.first_seen

    @property
    def dwell(self) -> float:
        return self.last_seen - self.zone_since if self.zone else 0.0


@dataclass
class TrackEvent:
    kind: str          # enter | exit | dwell
    track_id: int
    name: str
    zone: str
    seconds: float = 0.0
    severity: str = "info"

    def as_message(self) -> str:
        if self.kind == "enter":
            return f"CV: {self.name} #{self.track_id} вошёл в {self.zone}"
        if self.kind == "exit":
            return f"CV: {self.name} #{self.track_id} покинул {self.zone} ({self.seconds:.0f} с)"
        return f"CV: {self.name} #{self.track_id} в {self.zone} уже {self.seconds / 60:.0f} мин"

    @property
    def event_type(self) -> str:
        return {"enter": "CV_TRACK_ENTER",
                "exit": "CV_TRACK_EXIT",
                "dwell": "CV_LONG_DWELL"}[self.kind]


class IoUTracker:
    def __init__(self, iou_threshold: float = 0.3, max_age: float = 6.0,
                 min_hits: int = 2, dwell_seconds: float = 180.0) -> None:
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.min_hits = min_hits
        self.dwell_seconds = dwell_seconds
        self.tracks: list[Track] = []

    def reset(self) -> None:
        self.tracks.clear()

    def update(self, detections: list[dict], zones: dict[str, list[tuple[float, float]]],
               zone_of_point, now: float | None = None) -> tuple[list[Track], list[TrackEvent]]:
        """Сопоставляет детекции с треками и порождает события переходов."""
        import time as _time

        moment = _time.monotonic() if now is None else now
        events: list[TrackEvent] = []

        # 1. убираем слишком старые треки
        alive = [t for t in self.tracks if moment - t.last_seen <= self.max_age]
        self.tracks = alive

        # 2. жадное сопоставление по IoU внутри одного класса
        used: set[int] = set()
        for detection in detections:
            best: Track | None = None
            best_iou = self.iou_threshold
            for track in self.tracks:
                if id(track) in used or track.name != detection["name"]:
                    continue
                value = iou(track.bbox, detection["bbox"])
                if value > best_iou:
                    best_iou = value
                    best = track
            if best is not None:
                used.add(id(best))
                best.bbox = detection["bbox"]
                best.last_seen = moment
                best.hits += 1
            else:
                track = Track(id=next(_ids), name=detection["name"],
                              bbox=detection["bbox"], first_seen=moment,
                              last_seen=moment, zone_since=moment)
                self.tracks.append(track)
                used.add(id(track))

        # 3. зоны и события переходов
        for track in self.tracks:
            foot = ((track.bbox[0] + track.bbox[2]) / 2, track.bbox[3])
            zone = zone_of_point(foot, zones)

            if zone != track.zone:
                if track.zone and track.zone_since:
                    events.append(TrackEvent("exit", track.id, track.name, track.zone,
                                             moment - track.zone_since))
                if zone:
                    events.append(TrackEvent("enter", track.id, track.name, zone))
                    track.reported_enter = True
                track.zone = zone
                track.zone_since = moment
                track.reported_dwell = False
                continue

            if (zone and track.hits >= self.min_hits
                    and not track.reported_dwell
                    and moment - track.zone_since >= self.dwell_seconds):
                track.reported_dwell = True
                events.append(TrackEvent("dwell", track.id, track.name, zone,
                                         moment - track.zone_since, "warn"))

        return self.tracks, events

    def snapshot(self) -> list[dict]:
        return [
            {"id": t.id, "name": t.name, "zone": t.zone,
             "dwell": round(t.dwell, 1), "hits": t.hits}
            for t in self.tracks
        ]
