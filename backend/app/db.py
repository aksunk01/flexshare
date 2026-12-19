from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import settings

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(settings.database_url, open=True, kwargs={"row_factory": dict_row})
    return _pool


@contextmanager
def get_cursor():
    """A connection+cursor for one logical unit of work, committed on success."""
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            yield cur
