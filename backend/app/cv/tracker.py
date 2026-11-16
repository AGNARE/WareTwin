"""Подтверждение событий по нескольким кадрам.

Одиночная детекция — это ещё не событие: модель может мигнуть, кадр может
быть смазан, человек может пройти перед камерой. Поэтому событие считается
настоящим, только если один и тот же объект в одной и той же зоне встретился
в N кадрах подряд внутри окна наблюдения.

Это ровно тот приём, который в трекинге делает ByteTrack, только без
полноценного трекера: для «объект стоит у дока» достаточно счётчика попаданий.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class _Observation:
    hits: int = 0
    first_seen: float = 0.0
    last_seen: float = 0.0
    reported_at: float = field(default=-1e9)


class EventGate:
    """Пропускает только подтверждённые и не задублированные события."""

    def __init__(self, confirm_frames: int = 3, window_seconds: float = 20.0,
                 cooldown_seconds: float = 300.0) -> None:
        self.confirm_frames = max(1, confirm_frames)
        self.window_seconds = window_seconds
        self.cooldown_seconds = cooldown_seconds
        self._state: dict[tuple[str, str, str], _Observation] = {}

    def observe(self, site: str, hits: list[dict],
                now: float | None = None) -> list[dict]:
        """Возвращает только те попадания, которые пора показать пользователю."""
        moment = time.monotonic() if now is None else now
        confirmed: list[dict] = []

        for hit in hits:
            key = (site, hit["dock"], hit["name"])
            state = self._state.setdefault(key, _Observation(first_seen=moment, reported_at=-1e9))

            # окно истекло — начинаем счёт заново
            if moment - state.last_seen > self.window_seconds:
                state.hits = 0
                state.first_seen = moment

            state.hits += 1
            state.last_seen = moment

            if state.hits < self.confirm_frames:
                continue

            if moment - state.reported_at < self.cooldown_seconds:
                continue

            state.reported_at = moment
            state.hits = 0
            confirmed.append(hit)

        return confirmed

    def reset(self) -> None:
        self._state.clear()
