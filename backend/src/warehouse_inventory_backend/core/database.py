from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import BigInteger, Integer, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from warehouse_inventory_backend.core.config import get_settings

# Deterministic constraint names so Alembic migrations are stable across machines.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for every ORM model."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # Every `Mapped[int]` column (ids, foreign keys) is BIGINT, as in the ERD.
    # SQLite (handy for quick tests) only auto-increments INTEGER primary keys.
    type_annotation_map = {int: BigInteger().with_variant(Integer, "sqlite")}


_settings = get_settings()

# The engine connects lazily: nothing touches the database until a session is used.
engine = create_engine(_settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session]:
    """One session per request. Services call `commit()` explicitly; anything
    not committed is rolled back when the session closes."""
    with SessionLocal() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]
