from collections.abc import Generator
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _ensure_sqlite_dir(url: str) -> None:
    if url.startswith("sqlite:///"):
        db_path = Path(url.replace("sqlite:///", "", 1))
        db_path.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.database_url)

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from app.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # Lightweight additive migration for existing SQLite databases
    if settings.database_url.startswith("sqlite"):
        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.exec_driver_sql("PRAGMA table_info(sync_jobs)").fetchall()
            }
            if cols and "include_abstracts" not in cols:
                conn.exec_driver_sql(
                    "ALTER TABLE sync_jobs ADD COLUMN include_abstracts BOOLEAN NOT NULL DEFAULT 0"
                )
    # Lightweight additive migration for existing SQLite databases
    if settings.database_url.startswith("sqlite"):
        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.exec_driver_sql("PRAGMA table_info(sync_jobs)").fetchall()
            }
            if cols and "include_abstracts" not in cols:
                conn.exec_driver_sql(
                    "ALTER TABLE sync_jobs ADD COLUMN include_abstracts BOOLEAN NOT NULL DEFAULT 0"
                )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
