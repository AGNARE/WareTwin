"""Тесты трекера: ID сохраняются, зоны и простой дают события."""
from __future__ import annotations

from app.cv.tracks import IoUTracker, iou
from app.cv.zones import zone_of_point

# зона дока — квадрат в пикселях
ZONES = {"Bay 1": [(100, 100), (300, 100), (300, 300), (100, 300)]}


def det(name: str, bbox: list[float]) -> dict:
    return {"name": name, "bbox": bbox, "conf": 0.9}


def test_iou_basics():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert 0 < iou([0, 0, 10, 10], [5, 0, 15, 10]) < 1


def test_same_object_keeps_id():
    tracker = IoUTracker()
    tracks, _ = tracker.update([det("truck", [120, 120, 220, 220])], ZONES, zone_of_point, now=0.0)
    first_id = tracks[0].id

    tracks, _ = tracker.update([det("truck", [125, 122, 225, 222])], ZONES, zone_of_point, now=1.0)
    assert len(tracks) == 1
    assert tracks[0].id == first_id


def test_new_object_gets_new_id():
    tracker = IoUTracker()
    tracker.update([det("truck", [120, 120, 220, 220])], ZONES, zone_of_point, now=0.0)
    tracks, _ = tracker.update([det("truck", [600, 600, 700, 700])], ZONES, zone_of_point, now=1.0)
    assert len(tracks) == 2
    assert len({t.id for t in tracks}) == 2


def test_enter_and_exit_events():
    tracker = IoUTracker()
    # зона поменьше, чтобы объект успел из неё выехать, не потерявшись
    zone = {"Bay 1": [(100, 100), (260, 100), (260, 260), (100, 260)]}

    _, enter = tracker.update([det("truck", [120, 120, 220, 220])], zone, zone_of_point, now=0.0)
    assert any(ev.kind == "enter" for ev in enter)

    tracker.update([det("truck", [170, 150, 270, 250])], zone, zone_of_point, now=0.5)

    _, leave = tracker.update([det("truck", [200, 180, 300, 280])], zone, zone_of_point, now=1.0)
    assert any(ev.kind == "exit" for ev in leave)


def test_long_dwell_event():
    tracker = IoUTracker(dwell_seconds=2.0)
    tracker.update([det("truck", [120, 120, 220, 220])], ZONES, zone_of_point, now=0.0)
    tracker.update([det("truck", [121, 121, 221, 221])], ZONES, zone_of_point, now=1.0)
    _, events = tracker.update([det("truck", [122, 122, 222, 222])], ZONES, zone_of_point, now=2.5)
    dwell = [e for e in events if e.kind == "dwell"]
    assert dwell and "мин" in dwell[0].as_message()

    # второй раз не повторяется
    _, events = tracker.update([det("truck", [123, 123, 223, 223])], ZONES, zone_of_point, now=3.5)
    assert not [e for e in events if e.kind == "dwell"]


def test_old_tracks_expire():
    tracker = IoUTracker(max_age=5.0)
    tracker.update([det("truck", [120, 120, 220, 220])], ZONES, zone_of_point, now=0.0)
    tracker.update([], ZONES, zone_of_point, now=30.0)
    assert tracker.tracks == []
