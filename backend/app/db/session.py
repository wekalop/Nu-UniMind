"""Database engine and session.

Use `get_db` as a FastAPI dependency in routers:

    def endpoint(db: Session = Depends(get_db)): ...
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


# Create the database engine once and reuse it.
@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        echo=settings.debug and settings.log_level.upper() == "DEBUG",
    )


# Create the session factory once and reuse it.
@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


# FastAPI dependency: open a database session for one request and always close it.
def get_db() -> Iterator[Session]:
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()
