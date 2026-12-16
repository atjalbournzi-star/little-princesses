# tests/audit/test_perf4_soak_and_limit.py
# Wave 43 Permanent Gate 5 Check #65 (PERF4): Sustained Soak (P95/P99),
# Memory & Pool Leak Guard, Tenant Hygiene & Distributed Atomic Rate Limiting (<= 200 lines)

import gc
import os
import sys
import time
import tracemalloc
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psycopg2

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import db_client
from app import app as erp_app
from services.security.distributed_rate_limit import (
    check_distributed_rate_limit,
    purge_expired_rate_limits,
)
from tests.audit.test_multitenancy_pentest_helpers import (
    PENTEST_TIDS,
    assert_no_pentest_leftovers,
    cleanup_pentest_tenants,
    provision_dual_tenants,
)

_CLEAN_WHERE = (
    "bucket_key LIKE %s OR bucket_key LIKE 'rl:%%:TENANT-PENTEST-%%' "
    "OR bucket_key = 'rl:auth:public:127.0.0.1'"
)


def _cleanup_perf4_buckets(prefix: str):
    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute(f"DELETE FROM public.rate_limit_buckets WHERE {_CLEAN_WHERE};", (f"{prefix}%",))


def _assert_zero_perf4_buckets(prefix: str):
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute(f"SELECT COUNT(*) AS c FROM public.rate_limit_buckets WHERE {_CLEAN_WHERE};", (f"{prefix}%",))
        leftovers = int(cur.fetchone()["c"])
    assert leftovers == 0, f"PERF4 zero-pollution violated: {leftovers} rate_limit_buckets left behind"


def _verify_db_contract():
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = 'public.rate_limit_buckets'::regclass;")
        tbl = cur.fetchone()
        assert tbl and tbl["relrowsecurity"] and tbl["relforcerowsecurity"], "rate_limit_buckets missing FORCE RLS"
        cur.execute("SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = 'idx_rate_limit_buckets_expires_at';")
        assert cur.fetchone(), "Missing idx_rate_limit_buckets_expires_at"
        cur.execute("SELECT proconfig FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND proname = 'fn_check_rate_limit';")
        fn = cur.fetchone()
        assert fn and any(str(c).startswith("search_path=") for c in (fn["proconfig"] or [])), "fn_check_rate_limit search_path unpinned"
    with db_client.get_db_cursor(commit=False) as cur:
        cur.execute("SAVEPOINT sp_rl_deny;")
        try:
            cur.execute("SELECT COUNT(*) FROM public.rate_limit_buckets;")
            raise AssertionError("lp_app_tenant unexpectedly allowed direct SELECT on rate_limit_buckets")
        except psycopg2.Error as exc:
            assert exc.pgcode == "42501", f"Expected 42501 on direct table access, got {exc.pgcode}"
            cur.execute("ROLLBACK TO SAVEPOINT sp_rl_deny;")


def _wait_safe_window(window_secs: int = 60):
    rem = window_secs - (int(time.time()) % window_secs)
    if rem <= 4:
        time.sleep(rem + 0.3)


def _verify_distributed_limit_and_purge(prefix: str, auth_headers: dict) -> str:
    _wait_safe_window(60)
    race_key = f"{prefix}race"
    with ThreadPoolExecutor(max_workers=12) as ex:
        race_res = list(ex.map(lambda _: check_distributed_rate_limit(race_key, 5, 60), range(12)))
    allowed_n = sum(1 for r in race_res if r["allowed"])
    denied_n = sum(1 for r in race_res if not r["allowed"])
    assert allowed_n == 5 and denied_n == 7, f"Atomic race failure: allowed={allowed_n}, denied={denied_n}"
    assert all(r["retry_after"] >= 1 for r in race_res if not r["allowed"]), "Missing retry_after on denied checks"

    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute(
            "INSERT INTO public.rate_limit_buckets (bucket_key, window_start, hit_count, expires_at) "
            "VALUES (%s, now() - interval '10 minutes', 3, now() - interval '5 minutes') "
            "ON CONFLICT (bucket_key, window_start) DO NOTHING;",
            (f"{prefix}expired",),
        )
    purged = purge_expired_rate_limits(200)
    assert purged >= 1, f"Expected expired rate-limit bucket purge >= 1, got {purged}"

    old_lim, old_win = os.environ.get("RL_REPORT_LIMIT"), os.environ.get("RL_REPORT_WINDOW_SEC")
    try:
        _cleanup_perf4_buckets(prefix)
        _wait_safe_window(60)
        os.environ["RL_REPORT_LIMIT"], os.environ["RL_REPORT_WINDOW_SEC"] = "4", "60"

        def _hit(_):
            r = erp_app.test_client().get("/api/reports/trial-balance", headers=auth_headers)
            return r.status_code, r.headers.get("X-RateLimit-Limit"), r.headers.get("X-RateLimit-Remaining"), r.headers.get("Retry-After")

        with ThreadPoolExecutor(max_workers=6) as ex:
            http_res = list(ex.map(_hit, range(6)))
    finally:
        for k, v in (("RL_REPORT_LIMIT", old_lim), ("RL_REPORT_WINDOW_SEC", old_win)):
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    ok_200 = [r for r in http_res if r[0] == 200]
    lim_429 = [r for r in http_res if r[0] == 429]
    assert len(ok_200) == 4 and len(lim_429) == 2, f"HTTP distributed 429 mismatch: {http_res}"
    assert all(r[1] == "4" and r[2] is not None for r in ok_200), f"Missing X-RateLimit headers on 200: {ok_200}"
    assert all(r[3] and int(r[3]) >= 1 for r in lim_429), f"Missing Retry-After on 429: {lim_429}"
    return f"race=5/12,http_429=2/6,purged={purged}"


def _run_sustained_soak(prefix: str, ctx: dict) -> str:
    hdr_a, hdr_b = {"Authorization": ctx["A"]["headers"]["Authorization"]}, {"Authorization": ctx["B"]["headers"]["Authorization"]}
    tid_a, tid_b = PENTEST_TIDS[0], PENTEST_TIDS[1]
    paths = ("/api/reports/trial-balance", "/api/consolidation/trial-balance", "/api/inventory/transactions")

    def _op(idx: int):
        t0 = time.perf_counter()
        if idx % 3 == 0:
            exp_tid = tid_a if (idx % 2 == 0) else tid_b
            with db_client.get_db_cursor(commit=False, tenant_id=exp_tid) as cur:
                cur.execute("SELECT current_setting('app.current_tenant_id', true) AS tid;")
                seen_tid = cur.fetchone()["tid"]
            assert seen_tid == exp_tid, f"Pool tenant bleed detected: expected {exp_tid}, got {seen_tid}"
            check_distributed_rate_limit(f"{prefix}soak:{idx % 4}", 500, 60)
            return 200, (time.perf_counter() - t0) * 1000.0
        r = erp_app.test_client().get(paths[idx % len(paths)], headers=(hdr_a if idx % 2 == 0 else hdr_b))
        return r.status_code, (time.perf_counter() - t0) * 1000.0

    with ThreadPoolExecutor(max_workers=6) as warm:
        list(warm.map(_op, range(6)))

    gc.collect()
    tracemalloc.start()
    mem_before, _ = tracemalloc.get_traced_memory()
    all_res = []
    try:
        for wave in range(3):
            with ThreadPoolExecutor(max_workers=6) as ex:
                all_res.extend(list(ex.map(_op, range(wave * 12, (wave + 1) * 12))))
        gc.collect()
        mem_after, mem_peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    bad = [r for r in all_res if r[0] != 200]
    assert not bad, f"Soak wave failures (expected all 200): {bad[:6]}"
    lats = sorted(r[1] for r in all_res)
    p95 = lats[min(len(lats) - 1, int(len(lats) * 0.95))]
    p99 = lats[min(len(lats) - 1, int(len(lats) * 0.99))]
    ram_delta_mb = max(0.0, (mem_after - mem_before) / (1024.0 * 1024.0))
    peak_mb = mem_peak / (1024.0 * 1024.0)

    pstats = db_client.get_pool().stats()
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM pg_stat_activity WHERE datname = current_database() AND state = 'idle in transaction';")
        leaked_tx = int(cur.fetchone()["c"])

    is_loc = any(h in (db_client.get_active_database_url()[0] or "") for h in ("127.0.0.1", "localhost"))
    p95_lim, p99_lim = (3000.0, 4500.0) if is_loc else (6500.0, 9000.0)
    assert p95 < p95_lim and p99 < p99_lim, f"Soak SLA exceeded: p95={p95:.1f}ms, p99={p99:.1f}ms"
    assert ram_delta_mb < 30.0, f"Memory leak suspected: delta={ram_delta_mb:.2f}MB"
    assert pstats["active"] == 0 and leaked_tx == 0, f"Pool/TX leak detected: pool={pstats}, idle_tx={leaked_tx}"
    return f"soak=36/36(3x12),p95={p95:.0f}ms,p99={p99:.0f}ms,ram={ram_delta_mb:.2f}MB(peak={peak_mb:.1f}MB),pool_active=0,idle_tx=0"


def run_perf4_sustained_soak_load_and_distributed_limit():
    """PERF4 (#65): Sustained Soak P95/P99, RAM/Pool Leak Guard & Distributed Atomic 429."""
    _verify_db_contract()
    prefix = f"test:perf4:{uuid.uuid4().hex[:8]}:"
    try:
        ctx = provision_dual_tenants(erp_app.test_client())
        lim_tag = _verify_distributed_limit_and_purge(prefix, {"Authorization": ctx["A"]["headers"]["Authorization"]})
        _cleanup_perf4_buckets(prefix)
        soak_tag = _run_sustained_soak(prefix, ctx)
        return f"PERF4_PASS ({lim_tag} | {soak_tag} | tenant_bleed=0 | direct_tbl_denied=42501 | ZERO_POLLUTION=True)"
    finally:
        _cleanup_perf4_buckets(prefix)
        _assert_zero_perf4_buckets(prefix)
        cleanup_pentest_tenants(PENTEST_TIDS)
        assert_no_pentest_leftovers(PENTEST_TIDS)


if __name__ == "__main__":
    print(run_perf4_sustained_soak_load_and_distributed_limit())
