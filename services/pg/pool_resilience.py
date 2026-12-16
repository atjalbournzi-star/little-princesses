# services/pg/pool_resilience.py
# Non-blocking cloud PostgreSQL pool, idle-aware health probing & transparent recovery
# Architectural Standards: Strictly <= 220 lines per file

from collections import deque
import logging
import threading
import time
import psycopg2
import psycopg2.pool

logger = logging.getLogger("LittlePrincesses_DB_Resilience")
TRANSIENT_DB_ERRORS = (psycopg2.OperationalError, psycopg2.InterfaceError)
_IDLE_PROBE_SECS = 30.0
_LAST_OK_TS = {}


class NonBlockingPgPool:
    """Thread-safe pool that never holds its lock during cloud TCP/TLS connect or close."""

    def __init__(self, minconn, maxconn, dsn, **connect_kwargs):
        self.minconn = max(1, int(minconn))
        self.maxconn = max(self.minconn, int(maxconn))
        self._dsn = dsn
        self._connect_kwargs = connect_kwargs
        self._lock = threading.Lock()
        self._idle = deque()
        self._in_use = set()
        self.closed = False
        for _ in range(self.minconn):
            self._idle.append(self._open_conn())

    def _open_conn(self):
        conn = psycopg2.connect(self._dsn, **self._connect_kwargs)
        _LAST_OK_TS[id(conn)] = time.monotonic()
        return conn

    def getconn(self):
        slot_token = None
        with self._lock:
            if self.closed:
                raise psycopg2.pool.PoolError("connection pool is closed")
            if self._idle:
                conn = self._idle.pop()
                self._in_use.add(id(conn))
                return conn
            if len(self._in_use) >= self.maxconn:
                raise psycopg2.pool.PoolError("connection pool exhausted")
            slot_token = object()
            self._in_use.add(slot_token)

        try:
            conn = self._open_conn()
        except Exception:
            with self._lock:
                self._in_use.discard(slot_token)
            raise

        with self._lock:
            self._in_use.discard(slot_token)
            if self.closed:
                should_close = True
            else:
                self._in_use.add(id(conn))
                should_close = False
        if should_close:
            _LAST_OK_TS.pop(id(conn), None)
            try:
                conn.close()
            except Exception:
                pass
            raise psycopg2.pool.PoolError("connection pool is closed")
        return conn

    def putconn(self, conn, close=False):
        if conn is None:
            return
        cid = id(conn)
        should_close = close or getattr(conn, 'closed', 1) != 0
        with self._lock:
            self._in_use.discard(cid)
            if self.closed or should_close or len(self._idle) >= self.maxconn:
                should_close = True
            else:
                self._idle.append(conn)
        if should_close:
            _LAST_OK_TS.pop(cid, None)
            try:
                conn.close()
            except Exception:
                pass

    def stats(self):
        with self._lock:
            return {"active": len(self._in_use), "idle": len(self._idle), "maxconn": self.maxconn, "closed": self.closed}

    def closeall(self):
        with self._lock:
            self.closed = True
            to_close = list(self._idle)
            self._idle.clear()
            self._in_use.clear()
        for conn in to_close:
            _LAST_OK_TS.pop(id(conn), None)
            try:
                conn.close()
            except Exception:
                pass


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
            is_closed = isinstance(err, psycopg2.pool.PoolError) and "closed" in str(err).lower()
            pool_busy = isinstance(err, psycopg2.pool.PoolError) and not is_closed
            logger.warning("Pool getconn failed (attempt %d/%d): %s", attempt + 1, max_attempts, err)
            if not pool_busy and not is_closed:
                try: reset_pool_fn(p)
                except TypeError: reset_pool_fn()
            if attempt < max_attempts - 1:
                time.sleep(0.15 if is_closed else 0.4 * (attempt + 1))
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
        logger.warning("Discarded stale DB connection (attempt %d/%d)", attempt + 1, max_attempts)
        if attempt >= 1:
            try: reset_pool_fn(p)
            except TypeError: reset_pool_fn()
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
