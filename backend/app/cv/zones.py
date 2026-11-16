"""Связка «детекция → событие склада».

Камера отдаёт кадр и свою позу (позиция, цель, угол обзора). Мы проецируем
зоны доков из мировых координат в пиксели кадра и смотрим, какие детекции
в них попали. Так пиксели превращаются в события предметной области.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def _view_matrix(eye: Iterable[float], target: Iterable[float],
                 up: Iterable[float] = (0.0, 1.0, 0.0)) -> np.ndarray:
    eye_v = np.asarray(eye, dtype=float)
    forward = np.asarray(target, dtype=float) - eye_v
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.asarray(up, dtype=float))
    right /= np.linalg.norm(right)
    true_up = np.cross(right, forward)

    view = np.eye(4)
    view[0, :3] = right
    view[1, :3] = true_up
    view[2, :3] = -forward
    view[0, 3] = -right.dot(eye_v)
    view[1, 3] = -true_up.dot(eye_v)
    view[2, 3] = forward.dot(eye_v)
    return view


def _projection_matrix(fov_deg: float, aspect: float,
                       near: float = 0.1, far: float = 1000.0) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fov_deg) / 2)
    proj = np.zeros((4, 4))
    proj[0, 0] = f / aspect
    proj[1, 1] = f
    proj[2, 2] = (far + near) / (near - far)
    proj[2, 3] = (2 * far * near) / (near - far)
    proj[3, 2] = -1.0
    return proj


class Camera:
    def __init__(self, eye, target, fov, width, height) -> None:
        self.eye = np.asarray(eye, dtype=float)
        self.view = _view_matrix(eye, target)
        self.proj = _projection_matrix(float(fov), width / max(height, 1))
        self.width = float(width)
        self.height = float(height)

    def project(self, point: Iterable[float]) -> tuple[float, float] | None:
        p = np.array([*point, 1.0], dtype=float)
        clip = self.proj @ self.view @ p
        if clip[3] <= 0:
            return None
        ndc = clip[:3] / clip[3]
        if not (-1.2 <= ndc[0] <= 1.2 and -1.2 <= ndc[1] <= 1.2):
            return None
        return ((ndc[0] * 0.5 + 0.5) * self.width,
                (1 - (ndc[1] * 0.5 + 0.5)) * self.height)


def dock_zones(docks: list[dict], camera: Camera) -> dict[str, list[tuple[float, float]]]:
    """Полигоны зон доков в пикселях кадра."""
    zones: dict[str, list[tuple[float, float]]] = {}
    for dock in docks:
        x, z = float(dock["x"]), float(dock["z"])
        corners = [(x - 5.5, 0.0, z + 0.5), (x + 5.5, 0.0, z + 0.5),
                   (x + 5.5, 0.0, z + 9.0), (x - 5.5, 0.0, z + 9.0)]
        projected = [camera.project(c) for c in corners]
        if any(p is None for p in projected):
            continue
        zones[dock["code"]] = projected  # type: ignore[assignment]
    return zones


def _inside(point: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    x, y = point
    inside = False
    for i in range(len(polygon)):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % len(polygon)]
        if (y1 > y) != (y2 > y):
            cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1 + 1e-9)
            if x < cross:
                inside = not inside
    return inside


def zone_of_point(point: tuple[float, float],
                  zones: dict[str, list[tuple[float, float]]]) -> str | None:
    """В каком доке стоит объект (по нижней точке рамки)."""
    for code, polygon in zones.items():
        if _inside(point, polygon):
            return code
    return None


def match_detections(detections: list[dict], zones: dict[str, list[tuple[float, float]]],
                     min_conf: float = 0.45) -> list[dict]:
    """Какие детекции попали в зоны доков."""
    hits: list[dict] = []
    for detection in detections:
        if detection["conf"] < min_conf:
            continue
        x0, y0, x1, y1 = detection["bbox"]
        foot = ((x0 + x1) / 2, y1)  # нижняя точка рамки — «где стоит объект»
        for code, polygon in zones.items():
            if _inside(foot, polygon):
                hits.append({"dock": code, "name": detection["name"],
                             "conf": detection["conf"]})
                break
    return hits
