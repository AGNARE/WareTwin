"""Подключение к БД и лёгкие миграции под SQLite."""
from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from .config import DB_URL
from .models import Base

connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
engine = create_engine(DB_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


# колонки, появившиеся после первого релиза: create_all не добавляет их
# в существующую таблицу, поэтому доводим вручную
_ADDED_COLUMNS = {
    "ml_models": [
        ("weights", "VARCHAR(300) DEFAULT ''"),
    ],
}


def _migrate() -> None:
    if not DB_URL.startswith("sqlite"):
        return
    with engine.begin() as connection:
        for table, columns in _ADDED_COLUMNS.items():
            existing = {row[1] for row in connection.execute(text(f"PRAGMA table_info({table})"))}
            if not existing:
                continue
            for name, ddl in columns:
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def init_db() -> None:
    Base.metadata.create_all(engine)
    _migrate()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
