"""Koneksi database utama dan vault biometrik (terpisah)."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


class VaultBase(DeclarativeBase):
    """Metadata terpisah: tabel biometrik tidak pernah berada di database utama."""


def _make_engine(url: str) -> Engine:
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    eng = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _fk_on(dbapi_conn, _):  # pragma: no cover - trivial
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    return eng


@lru_cache(maxsize=None)
def engine_for(url: str) -> Engine:
    return _make_engine(url)


def main_engine() -> Engine:
    return engine_for(get_settings().db_url)


def vault_engine() -> Engine:
    return engine_for(get_settings().vault_db_url)


def SessionLocal() -> Session:
    return sessionmaker(bind=main_engine(), expire_on_commit=False)()


def VaultSession() -> Session:
    return sessionmaker(bind=vault_engine(), expire_on_commit=False)()


@contextmanager
def session_scope() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def create_all() -> None:
    """Dev/tes. Produksi: `alembic upgrade head` untuk database utama."""
    from . import models, vault  # noqa: F401  (registrasi tabel)
    Base.metadata.create_all(main_engine())
    VaultBase.metadata.create_all(vault_engine())
