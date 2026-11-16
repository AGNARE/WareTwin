"""Тесты геометрии CV: проекция камеры и попадание в зоны доков."""
from __future__ import annotations

from app.cv import zones as z


def test_camera_projects_point_into_frame():
    camera = z.Camera(eye=(0, 10, 40), target=(0, 0, 0), fov=50, width=800, height=600)
    point = camera.project((0, 0, 0))
    assert point is not None
    x, y = point
    assert 300 < x < 500
    assert 250 < y < 350


def test_camera_rejects_points_behind():
    camera = z.Camera(eye=(0, 5, 10), target=(0, 0, 0), fov=50, width=800, height=600)
    assert camera.project((0, 0, 100)) is None


def test_dock_zones_and_match():
    docks = [{"code": "Bay 1", "x": 0.0, "z": 18.0}]
    camera = z.Camera(eye=(0, 30, 60), target=(0, 0, 18), fov=45, width=800, height=600)
    zones = z.dock_zones(docks, camera)
    assert "Bay 1" in zones

    polygon = zones["Bay 1"]
    cx = sum(p[0] for p in polygon) / len(polygon)
    cy = sum(p[1] for p in polygon) / len(polygon)

    detections = [{
        "name": "truck",
        "conf": 0.9,
        "bbox": [cx - 40, cy - 60, cx + 40, cy + 20],  # нижняя точка внутри зоны
    }]
    hits = z.match_detections(detections, zones)
    assert hits and hits[0]["dock"] == "Bay 1"

    far_away = [{
        "name": "truck",
        "conf": 0.9,
        "bbox": [10, 10, 50, 40],
    }]
    assert z.match_detections(far_away, zones) == []


def test_low_confidence_is_ignored():
    docks = [{"code": "Bay 1", "x": 0.0, "z": 18.0}]
    camera = z.Camera(eye=(0, 30, 60), target=(0, 0, 18), fov=45, width=800, height=600)
    zones = z.dock_zones(docks, camera)
    polygon = zones["Bay 1"]
    cx = sum(p[0] for p in polygon) / len(polygon)
    cy = sum(p[1] for p in polygon) / len(polygon)

    weak = [{"name": "truck", "conf": 0.2, "bbox": [cx - 30, cy - 40, cx + 30, cy + 10]}]
    assert z.match_detections(weak, zones) == []
