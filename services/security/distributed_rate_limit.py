# services/security/distributed_rate_limit.py
# Wave 43 (PERF4): Distributed Atomic Rate Limiter (PostgreSQL Primary + Optional Redis)
# Architectural Standards: Strictly <= 200 lines per file

import logging
import math
import os
import threading
import time
from flask import g, jsonify, request
import db_client

logger = logging.getLogger("lp.distributed_rate_limit")
_LOCAL_LOCK = threading.Lock()
_LOCAL_BUCKETS = {}
_REDIS_CLIENT = None
_REDIS_INIT_DONE = False

_SCOPE_RULES = (
    ("auth", "POST", "exact", (
        "/api/auth/login", "/api/login", "/api/auth/mfa/verify",
        "/api/v1/auth/login", "/api/v1/auth/mfa/verify",
    ), "RL_AUTH_LIMIT", 240, "RL_AUTH_WINDOW_SEC", 60),
    ("webhook", "POST", "suffix", ("/webhook",), "RL_WEBHOOK_LIMIT", 240, "RL_WEBHOOK_WINDOW_SEC", 60),
    ("heavy_report", "GET", "prefix", (
        "/api/reports/", "/api/v1/accounting/reports/",
        "/api/consolidation/", "/api/v1/accounting/consolidation/",
        "/api/audit/export-package", "/api/auditor/export-package",
        "/api/backup/export", "/api/mfg/variance-report", "/api/factory/analytics",
    ), "RL_REPORT_LIMIT", 240, "RL_REPORT_WINDOW_SEC", 60),
)


def _env_int(name: str, default: int, min_val: int = 1) -> int:
    try:
        raw = str(os.environ.get(name, "")).strip()
        val = int(raw) if raw else default
        return val if val >= min_val else default
    except ValueError:
        return default


def _fmt(allowed: bool, hits: int, lim: int, retry: int, reset_ep: int, backend: str) -> dict:
    ok = bool(allowed)
    return {
        "allowed": ok, "current_hits": int(hits), "limit": int(lim),
        "remaining": max(0, int(lim) - int(hits)),
        "retry_after": 0 if ok else max(1, int(retry)),
        "reset_epoch": int(reset_ep), "backend": backend,
    }


def get_trusted_client_ip(req) -> str:
    """Extracts client IP without trusting spoofable X-Forwarded-For unless proxy hops are configured."""
    hops = _env_int("TRUSTED_PROXY_COUNT", 0, min_val=0)
    if hops > 0:
        xff = [p.strip() for p in (req.headers.get("X-Forwarded-For") or "").split(",") if p.strip()]
        if xff:
            return xff[max(0, len(xff) - hops)][:64]
    return str(req.remote_addr or "127.0.0.1").strip()[:64] or "127.0.0.1"


def _match_scope(path: str, method: str):
    p, m = (path or "").rstrip("/") or "/", (method or "GET").upper()
    for scope, req_m, mode, targets, lim_env, lim_def, win_env, win_def in _SCOPE_RULES:
        if m != req_m:
            continue
        hit = (
            (mode == "exact" and p in targets)
            or (mode == "suffix" and any(p.endswith(t) for t in targets))
            or (mode == "prefix" and any(p.startswith(t.rstrip("/")) for t in targets))
        )
        if hit:
            return scope, _env_int(lim_env, lim_def), _env_int(win_env, win_def)
    return None


def _get_redis_client():
    global _REDIS_CLIENT, _REDIS_INIT_DONE
    if (os.environ.get("RATE_LIMIT_BACKEND") or "postgres").strip().lower() != "redis":
        return None
    if _REDIS_INIT_DONE:
        return _REDIS_CLIENT
    _REDIS_INIT_DONE = True
    url = (os.environ.get("RATE_LIMIT_REDIS_URL") or "").strip()
    if not url:
        return None
    try:
        import redis
        _REDIS_CLIENT = redis.from_url(url, socket_timeout=1.5, socket_connect_timeout=1.5)
    except Exception as exc:
        logger.warning("Redis rate-limit backend unavailable; falling back to PostgreSQL: %s", exc)
        _REDIS_CLIENT = None
    return _REDIS_CLIENT


def _check_redis(bucket_key: str, limit: int, window_secs: int):
    client = _get_redis_client()
    if client is None:
        return None
    now = int(time.time())
    win_start = (now // window_secs) * window_secs
    reset_ep = win_start + window_secs
    rkey = f"{bucket_key}:{win_start}"
    pipe = client.pipeline(transaction=True)
    pipe.incr(rkey, 1)
    pipe.expire(rkey, window_secs + 2)
    hits = int(pipe.execute()[0])
    return _fmt(hits <= limit, hits, limit, reset_ep - now, reset_ep, "redis")


def _check_local_fallback(bucket_key: str, limit: int, window_secs: int) -> dict:
    """Emergency in-memory fail-closed guard if both Redis and PostgreSQL are unreachable."""
    now = int(time.time())
    win_start = (now // window_secs) * window_secs
    reset_ep = win_start + window_secs
    k = (bucket_key[:160], win_start)
    with _LOCAL_LOCK:
        if len(_LOCAL_BUCKETS) > 4096:
            for bk in [b for b in _LOCAL_BUCKETS if b[1] + window_secs < now]:
                _LOCAL_BUCKETS.pop(bk, None)
        hits = _LOCAL_BUCKETS.get(k, 0) + 1
        _LOCAL_BUCKETS[k] = hits
    return _fmt(hits <= limit, hits, limit, reset_ep - now, reset_ep, "memory_fallback")


def check_distributed_rate_limit(bucket_key: str, limit: int, window_secs: int) -> dict:
    """Atomically increments and evaluates a distributed fixed-window rate-limit bucket."""
    lim, win = max(1, int(limit)), max(1, int(window_secs))
    key = str(bucket_key or "").strip()[:160]
    if not key:
        raise ValueError("bucket_key must be non-empty")
    try:
        r_res = _check_redis(key, lim, win)
        if r_res is not None:
            return r_res
    except Exception as exc:
        logger.warning("Redis rate-limit check failed; falling back to PostgreSQL: %s", exc)
    try:
        with db_client.get_db_connection() as conn:
            conn.autocommit = True
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT allowed, current_hits, retry_after, reset_epoch "
                        "FROM public.fn_check_rate_limit(%s, %s, %s);",
                        (key, lim, win),
                    )
                    allowed, hits, retry, reset_ep = cur.fetchone()
            finally:
                if not conn.closed:
                    conn.autocommit = False
        return _fmt(allowed, hits, lim, retry, reset_ep, "postgres")
    except Exception as exc:
        logger.warning("PostgreSQL rate-limit check failed; using local fallback: %s", exc)
        return _check_local_fallback(key, lim, win)


def purge_expired_rate_limits(batch_limit: int = 1000) -> int:
    """Purges expired buckets from public.rate_limit_buckets in bounded batches."""
    with db_client.get_db_cursor(commit=True) as cur:
        cur.execute("SELECT public.fn_purge_expired_rate_limits(%s) AS deleted;", (int(batch_limit),))
        row = cur.fetchone()
    return int(row["deleted"]) if row else 0


def init_distributed_rate_limiter(flask_app):
    """Attaches distributed rate limiting before_request and X-RateLimit-* after_request hooks."""
    @flask_app.before_request
    def _enforce_distributed_limit():
        if request.method == "OPTIONS":
            return None
        if (os.environ.get("RL_DISTRIBUTED_ENABLED") or "1").strip().lower() in ("0", "false", "off"):
            return None
        matched = _match_scope(request.path, request.method)
        if not matched:
            return None
        scope, lim, win = matched
        tid = str(getattr(g, "tenant_id", "") or "public").strip() or "public"
        res = check_distributed_rate_limit(f"rl:{scope}:{tid}:{get_trusted_client_ip(request)}", lim, win)
        hdrs = {"X-RateLimit-Limit": str(res["limit"]), "X-RateLimit-Remaining": str(res["remaining"]), "X-RateLimit-Reset": str(res["reset_epoch"])}
        g._rate_limit_headers = hdrs
        if not res["allowed"]:
            retry = max(1, int(math.ceil(res["retry_after"])))
            resp = jsonify({"success": False, "error": "Too Many Requests", "message": "تم تجاوز الحد المسموح من الطلبات، يرجى المحاولة لاحقاً", "retry_after": retry})
            for hk, hv in hdrs.items():
                resp.headers[hk] = hv
            resp.headers["Retry-After"] = str(retry)
            return resp, 429
        return None

    @flask_app.after_request
    def _attach_rate_limit_headers(response):
        for hk, hv in (getattr(g, "_rate_limit_headers", None) or {}).items():
            response.headers.setdefault(hk, hv)
        return response
