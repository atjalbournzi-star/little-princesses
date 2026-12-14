# db_client.py
# Little Princesses ERP - Central PostgreSQL Connection Pool & Transactions Layer

import os
import sys
import threading
import logging
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool, extras
from dotenv import load_dotenv

# UTF-8 stdout configuration for Arabic logging
try:
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'): sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception: pass

logger = logging.getLogger("db_client")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] [DB_CLIENT]: %(message)s"))
    try:
        from services.observability.redaction import PIIRedactionFilter
        handler.addFilter(PIIRedactionFilter())
    except Exception:
        pass
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(BASE_DIR, '.env'))

DB_POOL_MIN = int(os.getenv("DB_POOL_MIN", "2"))
DB_POOL_MAX = int(os.getenv("DB_POOL_MAX", "20"))
DB_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))

_db_pool = None
_pool_semaphore = None
_pool_lock = threading.Lock()
_last_fail_time, _last_fail_err = 0, None

def get_active_database_url(mode=None):
    if mode is None: mode = os.getenv("DB_MODE", "cloud").strip().lower()
    if mode == "local":
        url = os.getenv("LOCAL_DATABASE_URL")
        if not url:
            host, port = os.getenv("LOCAL_DB_HOST", "localhost"), os.getenv("LOCAL_DB_PORT", "5432")
            dbname, user = os.getenv("LOCAL_DB_NAME", "little_princesses_erp"), os.getenv("LOCAL_DB_USER", "postgres")
            url = f"postgresql://{user}:{os.getenv('LOCAL_DB_PASSWORD', 'postgres')}@{host}:{port}/{dbname}"
        return url, "local"
    return os.getenv("DATABASE_URL"), "cloud"


def init_pool(minconn=None, maxconn=None, mode=None):
    global _db_pool, _pool_semaphore, _last_fail_time, _last_fail_err
    import time
    with _pool_lock:
        if _db_pool is not None and not _db_pool.closed:
            return _db_pool
        if time.time() - _last_fail_time < 0.15 and _last_fail_err:
            raise _last_fail_err
        min_c = minconn or DB_POOL_MIN
        max_c = maxconn or DB_POOL_MAX
        db_url, active_mode = get_active_database_url(mode)
        if not db_url or not db_url.strip():
            raise ValueError(f"DATABASE_URL not configured for mode ({active_mode})")
        logger.info(f"🔄 Initializing PostgreSQL connection pool ({active_mode}) [min={min_c}, max={max_c}]...")
        for attempt in range(4):
            try:
                from services.pg.pool_resilience import NonBlockingPgPool
                _db_pool = NonBlockingPgPool(
                    minconn=min_c, maxconn=max_c, dsn=db_url,
                    connect_timeout=min(DB_TIMEOUT, 15),
                    keepalives=1, keepalives_idle=15, keepalives_interval=10, keepalives_count=5
                )
                _pool_semaphore = threading.BoundedSemaphore(max_c)
                logger.info("✅ PostgreSQL connection pool created successfully.")
                _last_fail_err = None
                return _db_pool
            except Exception as e:
                if attempt < 3:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                _last_fail_time = time.time()
                _last_fail_err = e
                raise e


def get_pool(mode=None):
    global _db_pool
    if _db_pool is None or _db_pool.closed:
        return init_pool(mode=mode)
    return _db_pool


def reset_pool(expected_pool=None):
    global _db_pool, _pool_semaphore, _last_fail_time, _last_fail_err
    with _pool_lock:
        if expected_pool is not None and _db_pool is not expected_pool:
            return
        if _db_pool is not None and not _db_pool.closed:
            try: _db_pool.closeall()
            except Exception: pass
        _db_pool, _pool_semaphore, _last_fail_time, _last_fail_err = None, None, 0.0, None
        logger.warning("🔄 Connection pool reset for automatic network recovery.")


def close_pool():
    reset_pool()
    logger.info("✅ Connection pool closed.")


@contextmanager
def get_db_connection(mode=None):
    from services.pg.pool_resilience import acquire_healthy_connection, release_connection, TRANSIENT_DB_ERRORS
    get_pool(mode=mode)
    sem = _pool_semaphore
    acquired = sem.acquire(timeout=DB_TIMEOUT) if sem else False
    if sem and not acquired:
        raise psycopg2.pool.PoolError(f"Connection wait timeout exceeded ({DB_TIMEOUT}s)")
    conn, conn_pool, is_bad = None, None, False
    try:
        conn, conn_pool = acquire_healthy_connection(get_pool, reset_pool, mode=mode)
        yield conn
    except Exception as e:
        if isinstance(e, TRANSIENT_DB_ERRORS):
            is_bad = True
        if conn and not conn.closed:
            try: conn.rollback()
            except Exception: pass
        raise e
    finally:
        release_connection(conn, conn_pool, is_bad=is_bad)
        if acquired and sem:
            try: sem.release()
            except Exception: pass


@contextmanager
def get_db_cursor(commit=True, dict_cursor=True, mode=None, tenant_id=None, system_bypass=False):
    from services.security.tenant_context import apply_tenant_rls
    with get_db_connection(mode=mode) as conn:
        cursor_factory = extras.RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        try:
            apply_tenant_rls(cur, tenant_id=tenant_id, system_bypass=system_bypass)
            yield cur
            if commit:
                conn.commit()
            else:
                conn.rollback()
        except Exception as e:
            if not conn.closed:
                try: conn.rollback()
                except Exception: pass
            logger.error(f"❌ Query execution error (Rolled back): {e}")
            raise e
        finally:
            try: cur.close()
            except Exception: pass


def execute_query(query, params=None, fetch_one=False, fetch_all=False, commit=False, dict_cursor=True, mode=None, tenant_id=None, system_bypass=False):
    q_head = (query or '').lstrip().upper()
    is_read_only = (not commit) and (q_head.startswith('SELECT') or q_head.startswith('WITH'))
    attempts = 3 if is_read_only else 1
    for attempt in range(attempts):
        try:
            with get_db_cursor(commit=commit, dict_cursor=dict_cursor, mode=mode, tenant_id=tenant_id, system_bypass=system_bypass) as cur:
                cur.execute(query, params)
                if fetch_one:
                    res = cur.fetchone()
                    return dict(res) if (dict_cursor and res is not None) else res
                if fetch_all:
                    res = cur.fetchall()
                    return [dict(r) if dict_cursor else r for r in res]
                return cur.rowcount
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            if attempt >= attempts - 1:
                raise
            if attempt >= 1:
                reset_pool()


def execute_batch(query, param_list, commit=True, mode=None, tenant_id=None, system_bypass=False):
    with get_db_cursor(commit=commit, dict_cursor=False, mode=mode, tenant_id=tenant_id, system_bypass=system_bypass) as cur:
        extras.execute_batch(cur, query, param_list)
        return cur.rowcount


def test_connection(mode=None):
    try:
        db_url, active_mode = get_active_database_url(mode)
        if not db_url or not db_url.strip():
            return False, f"DATABASE_URL not configured for mode ({active_mode})."
        with get_db_cursor(commit=False, dict_cursor=False, mode=mode) as cur:
            cur.execute("SELECT version(), current_database(), current_user;")
            ver, dbname, user = cur.fetchone()
        info = f"✅ Connected ({active_mode}) | DB: {dbname} | User: {user} | Version: {ver[:45]}..."
        logger.info(info)
        return True, info
    except Exception as e:
        err = f"❌ Connection failed: {e}"
        logger.error(err)
        return False, err


if __name__ == "__main__":
    success, message = test_connection(sys.argv[1] if len(sys.argv) > 1 else None)
    print(message)
