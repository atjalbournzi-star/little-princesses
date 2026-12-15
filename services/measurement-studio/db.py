# services/measurement-studio/db.py
# Isolated PostgreSQL Pool for studio schema ONLY (search_path=studio)
# Hardened with TCP keepalives, liveness probe, and automatic stale-pool recovery.

import os
import time
import threading
from contextlib import contextmanager
import psycopg2
import psycopg2.pool
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from flask import g, has_request_context
from config import get_database_url

_POOL = None
_LOCK = threading.Lock()
_TRANSIENT = (psycopg2.OperationalError, psycopg2.InterfaceError)


def _get_pool() -> ThreadedConnectionPool:
    global _POOL
    with _LOCK:
        if _POOL is None or getattr(_POOL, 'closed', False):
            dsn = get_database_url()
            if not dsn:
                raise RuntimeError('STUDIO_DATABASE_URL / DATABASE_URL is not configured in .env')
            min_c = int(os.environ.get('DB_POOL_MIN', 1))
            max_c = int(os.environ.get('DB_POOL_MAX', 10))
            _POOL = ThreadedConnectionPool(
                min_c, max_c, dsn=dsn,
                connect_timeout=10, keepalives=1,
                keepalives_idle=15, keepalives_interval=10, keepalives_count=5,
            )
        return _POOL



def _checkout_verified_conn(max_tries=3):
    global _POOL
    last_err = None
    for idx in range(max_tries):
        p, conn = None, None
        try:
            p = _get_pool()
            conn = p.getconn()
            if getattr(conn, 'closed', 1) != 0:
                raise psycopg2.InterfaceError('closed studio connection')
            with conn.cursor() as probe:
                probe.execute('SELECT 1;')
            conn.rollback()
            return p, conn
        except Exception as err:
            last_err = err
            if conn is not None and p is not None:
                try:
                    p.putconn(conn, close=True)
                except Exception:
                    pass
            busy = isinstance(err, psycopg2.pool.PoolError) and 'closed' not in str(err).lower()
            if not busy:
                with _LOCK:
                    old_pool, _POOL = _POOL, None
                if old_pool is not None:
                    try:
                        old_pool.closeall()
                    except Exception:
                        pass
            if idx < max_tries - 1:
                time.sleep(0.35 * (idx + 1))
    raise last_err or psycopg2.OperationalError('Unable to checkout studio DB connection')


@contextmanager
def get_studio_cursor(commit=False, tenant_id=None):
    p, conn = _checkout_verified_conn()
    broken = False
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if tenant_id is not None:
                tid = str(tenant_id).strip()
            elif has_request_context():
                tid = str(getattr(g, 'tenant_id', None) or '').strip()
            else:
                tid = (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
            cur.execute(
                "SET LOCAL ROLE lp_app_tenant; "
                "SELECT set_config('app.current_tenant_id', %s, true), "
                "set_config('search_path', 'studio, pg_temp', true), "
                "set_config('lock_timeout', '10s', true), "
                "set_config('idle_in_transaction_session_timeout', '60s', true);",
                (tid,),
            )
            yield cur
        if commit:
            conn.commit()
        else:
            conn.rollback()
    except Exception as exc:
        broken = isinstance(exc, _TRANSIENT)
        if not getattr(conn, 'closed', 1):
            try:
                conn.rollback()
            except Exception:
                broken = True
        raise
    finally:
        is_dead = broken or getattr(conn, 'closed', 1) != 0
        try:
            p.putconn(conn, close=is_dead)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
