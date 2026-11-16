"""Конфигурация приложения. Всё настраивается переменными окружения."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# По умолчанию — SQLite-файл, чтобы проект запускался без docker.
# Для Postgres: WARETWIN_DB=postgresql+psycopg://user:pass@localhost:5432/waretwin
DB_URL = os.getenv("WARETWIN_DB", f"sqlite:///{(BASE_DIR / 'waretwin.db').as_posix()}")

# Сколько реальных секунд длится один тик
TICK_SECONDS = float(os.getenv("WARETWIN_TICK_SECONDS", "1.0"))

# Сколько минут модельного времени проходит за один тик
SIM_MINUTES_PER_TICK = float(os.getenv("WARETWIN_SIM_MINUTES", "1.0"))

# Начало модельных суток (минута от 00:00)
SIM_START_MINUTE = int(os.getenv("WARETWIN_SIM_START", str(8 * 60)))
