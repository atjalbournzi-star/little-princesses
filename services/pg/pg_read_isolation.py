# services/pg/pg_read_isolation.py
# Wave SCALE1: Heavy-Report Read Isolation (Logical Pool Guard + SET LOCAL Read-Only & Timeout)
# Architectural Standards: Strictly <= 220 lines, zero float, Supavisor Transaction-Pool safe

from contextlib import contextmanager
import os
import threading

from db_client import get_db_cursor

REPORT_MAX_CONCURRENT = max(1, int(os.getenv("REPORT_MAX_CONCURRENT", "2")))
REPORT_ACQUIRE_TIMEOUT_SEC = max(1, int(os.getenv("REPORT_ACQUIRE_TIMEOUT_SEC", "5")))
REPORT_STATEMENT_TIMEOUT_MS = max(500, int(os.getenv("REPORT_STATEMENT_TIMEOUT_MS", "8000")))

_REPORT_SEM = threading.BoundedSemaphore(REPORT_MAX_CONCURRENT)
_STATS_LOCK = threading.Lock()
_ACTIVE_REPORTS = 0
_REJECTED_REPORTS = 0


class ReportingPoolBusyError(RuntimeError):
    """Raised when heavy reporting concurrency limit is reached to protect POS/Atelier OLTP."""


def get_read_isolation_stats() -> dict:
    with _STATS_LOCK:
        return {
            "max_concurrent": REPORT_MAX_CONCURRENT,
            "active_reports": _ACTIVE_REPORTS,
            "rejected_reports": _REJECTED_REPORTS,
            "default_timeout_ms": REPORT_STATEMENT_TIMEOUT_MS,
        }


@contextmanager
def reporting_read_cursor(
    timeout_ms: int | None = None,
    tenant_id: str | None = None,
    use_readonly_role: bool = False,
    acquire_timeout_sec: int | None = None,
):
    """Acquire a bounded, transaction-local READ ONLY cursor with strict statement_timeout.

    Uses a logical semaphore over the shared connection pool so heavy reports never
    exhaust Supabase max_connections or starve POS/Atelier writes.
    """
    global _ACTIVE_REPORTS, _REJECTED_REPORTS
    wait_sec = REPORT_ACQUIRE_TIMEOUT_SEC if acquire_timeout_sec is None else max(0, int(acquire_timeout_sec))
    stmt_ms = REPORT_STATEMENT_TIMEOUT_MS if timeout_ms is None else max(100, min(int(timeout_ms), 60000))

    acquired = _REPORT_SEM.acquire(timeout=wait_sec)
    if not acquired:
        with _STATS_LOCK:
            _REJECTED_REPORTS += 1
        raise ReportingPoolBusyError(
            f"Reporting concurrency guard busy ({REPORT_MAX_CONCURRENT} active); retry shortly."
        )

    with _STATS_LOCK:
        _ACTIVE_REPORTS += 1
    try:
        with get_db_cursor(commit=False, tenant_id=tenant_id, system_bypass=use_readonly_role) as cur:
            cur.execute("SET LOCAL TRANSACTION READ ONLY;")
            cur.execute("SELECT set_config('statement_timeout', %s, true);", (f"{stmt_ms}ms",))
            if use_readonly_role:
                cur.execute("SET LOCAL ROLE lp_readonly_reporting;")
                if tenant_id:
                    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (str(tenant_id),))
            yield cur
    finally:
        with _STATS_LOCK:
            _ACTIVE_REPORTS = max(0, _ACTIVE_REPORTS - 1)
        _REPORT_SEM.release()
