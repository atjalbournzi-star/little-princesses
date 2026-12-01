# services/measurement-studio/db.py
# Isolated PostgreSQL Pool for studio schema ONLY (search_path=studio)
# Architectural Standards: Strictly <= 220 lines per file

from contextlib import contextmanager
import os
import threading
import psycopg2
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
                raise RuntimeError('STUDIO_DATABASE_URL / DATABASE_URL is not configured in .env')
            min_c = int(os.environ.get('DB_POOL_MIN', 1))
            max_c = int(os.environ.get('DB_POOL_MAX', 10))
            _POOL = ThreadedConnectionPool(min_c, max_c, dsn=dsn)
        return _POOL


@contextmanager
def get_studio_cursor(commit: bool = False):
    pool = _get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SET search_path TO studio;")
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)
