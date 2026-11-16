"""Общая настройка тестов: отдельная БД и быстрый тик."""
import os
import pathlib
import tempfile

DB = pathlib.Path(tempfile.gettempdir()) / "waretwin_test.db"
if DB.exists():
    DB.unlink()

os.environ["WARETWIN_DB"] = f"sqlite:///{DB.as_posix()}"
os.environ["WARETWIN_TICK_SECONDS"] = "0.05"
os.environ["WARETWIN_SIM_START"] = "480"
