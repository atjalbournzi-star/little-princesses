# services/marketing-growth/db.py
# Isolated PostgreSQL Pool for marketing schema ONLY (search_path=marketing)
# Architectural Standards: Strictly <= 220 lines per file

from contextlib import contextmanager
import os
import threading
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from config import get_database_url

_POOL = None
_LOCK = threading.RLock()


def _get_pool() -> ThreadedConnectionPool:
    global _POOL
    with _LOCK:
        if _POOL is None:
            dsn = get_database_url()
            if not dsn:
                raise RuntimeError('MARKETING_DATABASE_URL / DATABASE_URL is not configured in .env')
            min_c = int(os.environ.get('DB_POOL_MIN', 1))
            max_c = int(os.environ.get('DB_POOL_MAX', 10))
            _POOL = ThreadedConnectionPool(min_c, max_c, dsn=dsn)
        return _POOL


@contextmanager
def get_marketing_cursor(commit: bool = False):
    pool = _get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SET search_path TO marketing;")
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)
