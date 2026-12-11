# services/observability/health.py
# Real Liveness (/health) & Readiness (/ready) Dependency Probes (DB + Pool + Workers)
# Architectural Standards: Strictly <= 220 lines per file

import threading
import time
from typing import Callable, Tuple
from .alerts import emit_critical_alert
from .redaction import redact_text
from .structured_logging import get_current_context

_PROBES_LOCK = threading.Lock()
_EXTRA_PROBES = {}


def register_readiness_probe(name: str, fn: Callable[[], dict]):
    with _PROBES_LOCK:
        _EXTRA_PROBES[str(name)] = fn


def unregister_readiness_probe(name: str):
    with _PROBES_LOCK:
        _EXTRA_PROBES.pop(str(name), None)


def _probe_database() -> dict:
    start = time.perf_counter()
    try:
        import db_client
        with db_client.get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                row = cur.fetchone()
        ok = bool(row and row[0] == 1)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        pool_obj = getattr(db_client, "_db_pool", None)
        pool_ok = pool_obj is not None and not getattr(pool_obj, "closed", False)
        return {
            "ok": ok and pool_ok,
            "latency_ms": latency_ms,
            "pool_open": pool_ok,
            "pool_max": getattr(db_client, "DB_POOL_MAX", None),
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "pool_open": False,
            "error": redact_text(f"{type(exc).__name__}: {exc}"),
        }


def _probe_extra_dependencies() -> dict:
    with _PROBES_LOCK:
        probes = dict(_EXTRA_PROBES)
    results = {}
    for name, fn in probes.items():
        start = time.perf_counter()
        try:
            res = fn() or {}
            ok = bool(res.get("ok", True))
            results[name] = {
                **res,
                "ok": ok,
                "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
            }
        except Exception as exc:
            results[name] = {
                "ok": False,
                "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
                "error": redact_text(f"{type(exc).__name__}: {exc}"),
            }
    return results


def evaluate_readiness(emit_alert_on_fail: bool = True) -> Tuple[dict, int]:
    """Probes PostgreSQL, connection pool, and registered workers; returns 503 if unhealthy."""
    ctx = get_current_context()
    checks = {"database": _probe_database()}
    checks.update(_probe_extra_dependencies())

    failed = [name for name, res in checks.items() if not res.get("ok")]
    is_ready = len(failed) == 0

    if not is_ready and emit_alert_on_fail:
        emit_critical_alert(
            "READINESS_FAILURE",
            f"Readiness probe failed for dependencies: {', '.join(failed)}",
            severity="CRITICAL",
            fingerprint=f"ready:{','.join(sorted(failed))}",
            details={"failed": failed, "checks": checks},
        )

    body = {
        "status": "ready" if is_ready else "not_ready",
        "ready": is_ready,
        "service": "Little Princesses ERP Core",
        "trace_id": ctx.get("trace_id"),
        "checks": checks,
    }
    return body, (200 if is_ready else 503)
