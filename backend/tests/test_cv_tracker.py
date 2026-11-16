"""Тесты подтверждения событий по кадрам."""
from __future__ import annotations

from app.cv.tracker import EventGate


def hit(dock: str = "Bay 1", name: str = "truck") -> dict:
    return {"dock": dock, "name": name, "conf": 0.9}


def test_single_frame_is_not_an_event():
    gate = EventGate(confirm_frames=3, window_seconds=10, cooldown_seconds=60)
    assert gate.observe("SL-01", [hit()], now=0.0) == []
    assert gate.observe("SL-01", [hit()], now=1.0) == []
    confirmed = gate.observe("SL-01", [hit()], now=2.0)
    assert len(confirmed) == 1


def test_gap_resets_counter():
    gate = EventGate(confirm_frames=3, window_seconds=5, cooldown_seconds=60)
    gate.observe("SL-01", [hit()], now=0.0)
    gate.observe("SL-01", [hit()], now=1.0)
    # слишком долгая пауза — счёт начинается заново
    assert gate.observe("SL-01", [hit()], now=30.0) == []
    gate.observe("SL-01", [hit()], now=31.0)
    assert len(gate.observe("SL-01", [hit()], now=32.0)) == 1


def test_cooldown_blocks_repeat():
    gate = EventGate(confirm_frames=2, window_seconds=30, cooldown_seconds=60)
    gate.observe("SL-01", [hit()], now=0.0)
    assert len(gate.observe("SL-01", [hit()], now=1.0)) == 1
    # то же событие в пределах кулдауна не повторяется
    gate.observe("SL-01", [hit()], now=2.0)
    assert gate.observe("SL-01", [hit()], now=3.0) == []
    # после кулдауна — снова можно
    gate.observe("SL-01", [hit()], now=70.0)
    assert len(gate.observe("SL-01", [hit()], now=71.0)) == 1


def test_different_zones_are_independent():
    gate = EventGate(confirm_frames=2, window_seconds=30, cooldown_seconds=60)
    gate.observe("SL-01", [hit("Bay 1")], now=0.0)
    gate.observe("SL-01", [hit("Bay 2")], now=0.5)
    confirmed = gate.observe("SL-01", [hit("Bay 1"), hit("Bay 2")], now=1.0)
    assert {c["dock"] for c in confirmed} == {"Bay 1", "Bay 2"}


def test_sites_are_independent():
    gate = EventGate(confirm_frames=2, window_seconds=30, cooldown_seconds=60)
    gate.observe("SL-01", [hit()], now=0.0)
    gate.observe("WH-03", [hit()], now=0.0)
    assert len(gate.observe("SL-01", [hit()], now=1.0)) == 1
    assert len(gate.observe("WH-03", [hit()], now=1.0)) == 1
