"""PostgreSQL access (psycopg 3). SQL is explicit and lives next to each module."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import get_settings

_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        url = get_settings().database_url
        kwargs = {"row_factory": dict_row}
        if "pooler" in url:              # PgBouncer-style pooled endpoint (e.g. Neon): no server-side prepares
            kwargs["prepare_threshold"] = None
        _pool = ConnectionPool(url, min_size=1, max_size=10, kwargs=kwargs, open=True)
    return _pool


def reset_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
    _pool = None


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    """Transaction-scoped connection: commits on success, rolls back on error."""
    with pool().connection() as conn:
        yield conn


def get_conn() -> Iterator[psycopg.Connection]:          # FastAPI dependency
    with connect() as conn:
        yield conn
