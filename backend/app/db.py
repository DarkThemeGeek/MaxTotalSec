"""Database connection helper (psycopg 3). Rows come back as dicts."""

import logging
import time

import psycopg
from psycopg.rows import dict_row

from backend.app.config import settings

log = logging.getLogger(__name__)


def connect(retries: int = 30, delay: float = 2.0) -> psycopg.Connection:
    """Open a connection, retrying while Postgres is still starting up."""
    for attempt in range(1, retries + 1):
        try:
            return psycopg.connect(settings.database_url, autocommit=True, row_factory=dict_row)
        except psycopg.OperationalError as exc:
            log.warning("Database not ready (attempt %s/%s): %s", attempt, retries, exc)
            time.sleep(delay)
    raise RuntimeError("Could not connect to the database")


# ---- Connection pool for the API (many requests at once) ---------------------------------
_pool = None


def open_pool():
    from psycopg_pool import ConnectionPool
    global _pool
    _pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=True,
                           kwargs={"autocommit": True, "row_factory": dict_row})
    _pool.wait(timeout=60)


def close_pool():
    if _pool is not None:
        _pool.close()


def get_conn():
    """FastAPI dependency: one pooled connection per request."""
    with _pool.connection() as conn:
        yield conn
