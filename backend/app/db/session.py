from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from urllib.parse import unquote, urlparse

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite"):
        return
    if url in {"sqlite://", "sqlite:///:memory:", "sqlite:///:memory"}:
        return
    if url.startswith("sqlite:////"):
        parsed = urlparse(url)
        path = Path(unquote(parsed.path))
    elif url.startswith("sqlite:///"):
        path = Path(unquote(url.removeprefix("sqlite:///")))
    else:
        return
    path.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_parent(settings.database_url)
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
