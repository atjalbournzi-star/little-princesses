# services/pg/pool_resilience.py
# Idle-aware connection health probing and transparent pool recovery for cloud networks

import time
import logging
import psycopg2
import psycopg2.pool

logger = logging.getLogger("LittlePrincesses_DB_Resilience")
TRANSIENT_DB_ERRORS = (psycopg2.OperationalError, psycopg2.InterfaceError)
_IDLE_PROBE_SECS = 8.0
_LAST_OK_TS = {}


def is_connection_healthy(conn, force_probe=False):
    """Verify connection state; only issue SELECT 1 if idle beyond threshold or forced."""
    if not conn or getattr(conn, 'closed', 1) != 0:
        return False
    try:
        if conn.autocommit:
            conn.autocommit = False
        if conn.status != psycopg2.extensions.STATUS_READY:
            conn.rollback()
        cid = id(conn)
        now = time.monotonic()
        if force_probe or (now - _LAST_OK_TS.get(cid, 0.0)) >= _IDLE_PROBE_SECS:
            with conn.cursor() as probe:
                probe.execute("SELECT 1;")
            if conn.status != psycopg2.extensions.STATUS_READY:
                conn.rollback()
        _LAST_OK_TS[cid] = now
        return True
    except Exception:
        _LAST_OK_TS.pop(id(conn), None)
        return False


def acquire_healthy_connection(get_pool_fn, reset_pool_fn, mode=None, max_attempts=4):
    """Acquire a verified healthy connection, rebuilding stale pools transparently."""
    last_err = None
    for attempt in range(max_attempts):
        conn, p = None, None
        try:
            p = get_pool_fn(mode=mode)
            conn = p.getconn()
        except Exception as err:
            last_err = err
            pool_busy = isinstance(err, psycopg2.pool.PoolError) and "closed" not in str(err).lower()
            logger.warning("Pool getconn failed (attempt %d/%d): %s", attempt + 1, max_attempts, err)
            if not pool_busy:
                reset_pool_fn()
            if attempt < max_attempts - 1:
                time.sleep(0.4 * (attempt + 1))
                continue
            raise

        if is_connection_healthy(conn, force_probe=(attempt > 0)):
            return conn, p

        if conn:
            _LAST_OK_TS.pop(id(conn), None)
            try:
                p.putconn(conn, close=True)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass
        logger.warning(" Discarded stale DB connection (attempt %d/%d)", attempt + 1, max_attempts)
        if attempt >= 1:
            reset_pool_fn()
        if attempt < max_attempts - 1:
            time.sleep(0.35 * (attempt + 1))

    raise last_err or psycopg2.OperationalError("Unable to acquire a healthy database connection")


def release_connection(conn, conn_pool, is_bad=False):
    """Safely reset or close a connection back to its originating pool."""
    if not conn:
        return
    cid = id(conn)
    if not conn_pool or getattr(conn_pool, 'closed', True):
        _LAST_OK_TS.pop(cid, None)
        try:
            conn.close()
        except Exception:
            pass
        return
    close_conn = is_bad or getattr(conn, 'closed', 1) != 0
    if not close_conn:
        try:
            if conn.autocommit:
                conn.autocommit = False
            if conn.status != psycopg2.extensions.STATUS_READY:
                conn.rollback()
            _LAST_OK_TS[cid] = time.monotonic()
        except Exception:
            close_conn = True
    if close_conn:
        _LAST_OK_TS.pop(cid, None)
    try:
        conn_pool.putconn(conn, close=close_conn)
    except Exception:
        _LAST_OK_TS.pop(cid, None)
        try:
            conn.close()
        except Exception:
            pass
