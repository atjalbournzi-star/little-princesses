# services/marketing-growth/db.py
# Isolated PostgreSQL Pool for marketing schema ONLY (search_path=marketing)
# Architectural Standards: Strictly <= 220 lines per file

from contextlib import contextmanager
import os
import re
import threading
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from flask import g, has_request_context
from config import get_database_url

_POOL = None
_LOCK = threading.RLock()
_IDLE_PROBE_SECS = 30.0
_LAST_OK_TS = {}


def _create_pool() -> ThreadedConnectionPool:
    dsn = get_database_url()
    if not dsn:
        raise RuntimeError('MARKETING_DATABASE_URL / DATABASE_URL is not configured in .env')
    min_c = int(os.environ.get('DB_POOL_MIN', 1))
    max_c = int(os.environ.get('DB_POOL_MAX', 10))
    last_err = None
    for attempt in range(3):
        try:
            return ThreadedConnectionPool(
                min_c, max_c, dsn=dsn,
                connect_timeout=10, keepalives=1,
                keepalives_idle=20, keepalives_interval=5, keepalives_count=4,
            )
        except psycopg2.OperationalError as exc:
            last_err = exc
            time.sleep(0.5 * (attempt + 1))
    raise last_err


def _get_pool() -> ThreadedConnectionPool:
    global _POOL
    with _LOCK:
        if _POOL is None:
            _POOL = _create_pool()
        return _POOL


def _reset_pool():
    global _POOL
    with _LOCK:
        if _POOL is not None:
            try:
                _POOL.closeall()
            except Exception:
                pass
            _POOL = None
        _LAST_OK_TS.clear()


def _acquire_marketing_conn():
    for attempt in range(2):
        pool = _get_pool()
        conn = pool.getconn()
        try:
            if getattr(conn, 'closed', 0):
                raise psycopg2.InterfaceError('closed connection')
            if conn.status != psycopg2.extensions.STATUS_READY:
                conn.rollback()
            now = time.monotonic()
            if attempt > 0 or (now - _LAST_OK_TS.get(id(conn), 0.0)) >= _IDLE_PROBE_SECS:
                with conn.cursor() as chk_cur:
                    chk_cur.execute("SELECT 1;")
                conn.rollback()
            _LAST_OK_TS[id(conn)] = now
            return pool, conn
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            _LAST_OK_TS.pop(id(conn), None)
            try:
                pool.putconn(conn, close=True)
            except Exception:
                pass
            _reset_pool()
            if attempt == 1:
                raise


@contextmanager
def get_marketing_cursor(commit: bool = False, tenant_id: str = None):
    pool, conn = _acquire_marketing_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            tid = (
                str(tenant_id).strip() if tenant_id is not None
                else (str(getattr(g, 'tenant_id', None) or '').strip() if has_request_context()
                      else (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip())
            )
            cur.execute(
                "SET LOCAL search_path TO marketing; "
                "SET LOCAL ROLE lp_app_tenant; "
                "SELECT set_config('app.current_tenant_id', %s, true);",
                (tid,),
            )
            yield cur
        if commit:
            conn.commit()
        else:
            conn.rollback()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        if not getattr(conn, 'closed', 1):
            _LAST_OK_TS[id(conn)] = time.monotonic()
        else:
            _LAST_OK_TS.pop(id(conn), None)
        try:
            pool.putconn(conn)
        except Exception:
            pass


def resolve_webhook_tenant_config(tenant_ref: str = None) -> dict:
    """Resolves per-tenant webhook HMAC secret via SECURITY DEFINER before write tx."""
    ref = str(tenant_ref or '').strip() or (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
    with get_marketing_cursor(commit=False, tenant_id='') as cur:
        cur.execute(
            "SELECT tenant_id, tenant_slug, webhook_secret, verify_token, is_active "
            "FROM marketing.fn_resolve_webhook_config(%s);", (ref,)
        )
        row = cur.fetchone()
        return dict(row) if row else None


def fetch_marketing_rows(sql: str, params=None) -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute(sql, params) if params is not None else cur.execute(sql)
        return [dict(r) for r in (cur.fetchall() or [])]


def fetch_marketing_with_children(parent_sql: str, child_sql: str, id_key: str, child_key: str) -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute(parent_sql)
        rows = [dict(r) for r in (cur.fetchall() or [])]
        if not rows:
            return rows
        parent_ids = list(dict.fromkeys(r[id_key] for r in rows if r.get(id_key) is not None))
        batch_sql, n_sub = re.subn(
            rf"({re.escape(id_key)}\s*=\s*)%s(?=\s|;|\)|$)",
            r"\1ANY(%s)",
            child_sql,
            count=1,
        )
        if n_sub == 1 and parent_ids:
            cur.execute(batch_sql, (parent_ids,))
            grouped = {}
            for m in (cur.fetchall() or []):
                item = dict(m)
                grouped.setdefault(item.get(id_key), []).append(item)
            for row in rows:
                row[child_key] = list(grouped.get(row.get(id_key), []))
            return rows
        for row in rows:
            cur.execute(child_sql, (row[id_key],))
            row[child_key] = [dict(m) for m in (cur.fetchall() or [])]
        return rows
