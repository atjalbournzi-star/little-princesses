# tests/audit/test_performance_audit.py
# Wave 12 Permanent Performance, Indexing, Concurrency & SLA Audit Suite (PERF1..PERF2)
# Architectural Standards: Strictly <= 220 lines per file

import re
import shutil
import sys
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from psycopg2.extras import execute_values

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import db_client
from app import app as erp_app
from services.pg.pg_tenant_provisioning import provision_tenant_atomic
from services.security.rbac import invalidate_user_auth_cache
from tests.audit.test_multitenancy_pentest_helpers import (
    PENTEST_TIDS, _CLEANUP_DO_SQL, provision_dual_tenants,
    cleanup_pentest_tenants, assert_no_pentest_leftovers,
)

PERF_TID = "TENANT-PERF-01"
EXPECTED_M023_INDEXES = {
    "idx_je_tenant_status_date", "idx_jel_tenant_acc_entry", "idx_jel_tenant_entry_acc",
    "idx_coa_tenant_group_code", "idx_inv_txns_tenant_created", "idx_orders_tenant_date_created",
    "idx_purchases_tenant_date", "idx_payments_tenant_customer_order",
    "idx_audit_logs_tenant_created", "idx_prod_orders_tenant_status_stage",
}


def _cleanup_perf_tenant():
    invalidate_user_auth_cache(tenant_id=PERF_TID)
    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("SET LOCAL session_replication_role = 'replica';")
        cur.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
        cur.execute("SELECT set_config('app.pentest_cleanup_tids', %s, true);", (PERF_TID,))
        cur.execute(_CLEANUP_DO_SQL)
    st_dir = _ROOT / "storage" / PERF_TID
    if st_dir.exists():
        shutil.rmtree(st_dir, ignore_errors=True)
    assert_no_pentest_leftovers([PERF_TID])


def _seed_perf_dataset(cur, base_date, uid, wh_id, acc_dr, acc_cr):
    je_rows, jl_rows = [], []
    for i in range(1, 401):
        jid = f"JV-PERF-{i:05d}"
        je_rows.append((jid, f"JV-P-{i:05d}", base_date, f"Perf {i}", acc_dr, acc_cr, 100.0, 100.0, 100.0, "YER", 1.0, "Manual", jid, "Posted", uid, PERF_TID))
        jl_rows.append((f"JVL-P-{i:05d}-1", jid, acc_dr, "Dr", 100.0, 0.0, 100.0, 0.0, PERF_TID))
        jl_rows.append((f"JVL-P-{i:05d}-2", jid, acc_cr, "Cr", 0.0, 100.0, 0.0, 100.0, PERF_TID))
    execute_values(cur, "INSERT INTO public.journal_entries (id,entry_no,entry_date,description,debit_account_id,credit_account_id,amount,total_amount,base_amount,currency,exchange_rate,ref_type,ref_id,status,created_by,tenant_id) VALUES %s;", je_rows, page_size=200)
    execute_values(cur, "INSERT INTO public.journal_entry_lines (id,entry_id,account_id,line_description,debit,credit,debit_base,credit_base,tenant_id) VALUES %s;", jl_rows, page_size=400)

    emp_rows = [(f"EMP-P-{i:03d}", f"Tech {i:02d}", "Tailor", "Active", "YER", PERF_TID) for i in range(1, 16)]
    execute_values(cur, "INSERT INTO public.employees (id,name,role,status,currency,tenant_id) VALUES %s;", emp_rows, page_size=50)

    po_rows = [
        (f"PO-P-{i:04d}", f"PON-P-{i:04d}", f"Dress {(i % 8) + 1}", "Completed", "تم التسليم ", 1, 2.5, f"Tech {((i + 3) % 15) + 1:02d}", f"Tech {(i % 15) + 1:02d}", 500, 1500, 4.9, PERF_TID)
        for i in range(1, 121)
    ]
    execute_values(cur, "INSERT INTO public.production_orders (id,production_order_no,product_name,status,stage,pieces_count,cut_meters,cutter_name,tailor_name,cutter_wage,tailor_wage,quality_score,tenant_id) VALUES %s;", po_rows, page_size=120)

    cur.execute("INSERT INTO public.inventory (id,item_code,name,category,unit,quantity,unit_cost,status,tenant_id) VALUES ('MAT-PERF-001','PERF-FAB-01','Perf Silk','Fabric','Meter',300.0,100.0,'InStock',%s);", (PERF_TID,))
    itx_rows = [(f"ITX-P-{i:05d}", "MAT-PERF-001", wh_id, "PURCHASE", 1.0, 100.0, "perf", f"R-{i}", uid, base_date, PERF_TID) for i in range(1, 3001)]
    execute_values(cur, "INSERT INTO public.inventory_transactions (id,inventory_id,warehouse_id,transaction_type,quantity,unit_cost,reference_type,reference_id,created_by,transaction_date,tenant_id) VALUES %s;", itx_rows, page_size=500)


def _explain_exec_ms(cur, sql, params=None):
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params)
    text = "\n".join(r["QUERY PLAN"] for r in cur.fetchall())
    m = re.search(r"Execution Time:\s*([0-9.]+)\s*ms", text)
    return (float(m.group(1)) if m else 9999.0), text


def run_perf1_composite_rls_indexes_and_explain_plans():
    """PERF1: Verifies 10/10 Migration 023 composite RLS indexes & indexed EXPLAIN plans (<150ms DB)."""
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND indexname = ANY(%s);", (list(EXPECTED_M023_INDEXES),))
        found = {r["indexname"] for r in cur.fetchall()}
    missing = EXPECTED_M023_INDEXES - found
    assert not missing, f"Missing Migration 023 composite RLS indexes: {sorted(missing)}"

    _cleanup_perf_tenant()
    try:
        provision_tenant_atomic({
            "tenant_id": PERF_TID, "name": "Perf Gate Atelier", "subdomain": "perf-gate-01",
            "currency": "YER", "admin_username": "admin", "admin_password": "PerfPass#2026",
        }, actor_id="PERF-GATE")
        with db_client.get_db_cursor(commit=True, tenant_id=PERF_TID) as cur:
            cur.execute("SELECT id FROM public.chart_of_accounts WHERE (is_group = FALSE OR is_group IS NULL) ORDER BY account_code;")
            leaves = [r["id"] for r in cur.fetchall()]
            acc_dr, acc_cr = leaves[0], leaves[-1]
            cur.execute("SELECT id FROM public.warehouses LIMIT 1;")
            wh_id = cur.fetchone()["id"]
            cur.execute("SELECT id FROM public.users LIMIT 1;")
            uid = cur.fetchone()["id"]
            cur.execute("SELECT start_date FROM public.fiscal_periods WHERE is_locked = FALSE ORDER BY start_date ASC LIMIT 1;")
            fp = cur.fetchone()
            base_date = str(fp["start_date"]) if fp else "2026-06-15"
            _seed_perf_dataset(cur, base_date, uid, wh_id, acc_dr, acc_cr)

        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute("ANALYZE public.journal_entries, public.journal_entry_lines, public.chart_of_accounts, public.production_orders, public.employees, public.inventory_transactions;")

        with db_client.get_db_cursor(commit=False, tenant_id=PERF_TID) as cur:
            tb_ms, tb_plan = _explain_exec_ms(cur, """
                WITH line_totals AS (
                    SELECT l.account_id, COALESCE(SUM(l.debit_base),0) AS td, COALESCE(SUM(l.credit_base),0) AS tc
                    FROM journal_entry_lines l JOIN journal_entries j ON l.entry_id = j.id
                    WHERE j.status IN ('Posted', 'Reversed') GROUP BY l.account_id
                )
                SELECT a.id, a.account_code, COALESCE(m.td,0), COALESCE(m.tc,0)
                FROM chart_of_accounts a LEFT JOIN line_totals m ON m.account_id = a.id
                WHERE (a.is_group = FALSE OR a.is_group IS NULL) ORDER BY a.account_code ASC;
            """)
            gl_ms, gl_plan = _explain_exec_ms(cur, """
                SELECT l.id, j.id, j.entry_date, l.debit_base, l.credit_base
                FROM journal_entry_lines l JOIN journal_entries j ON l.entry_id = j.id
                LEFT JOIN chart_of_accounts a ON a.id = l.account_id
                WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = %s
                ORDER BY j.entry_date ASC, j.created_at ASC, j.id ASC, l.id ASC LIMIT 1000;
            """, (acc_dr,))
            inv_ms, inv_plan = _explain_exec_ms(cur, """
                SELECT t.id, i.name, w.name, u.username
                FROM inventory_transactions t
                LEFT JOIN inventory i ON t.inventory_id = i.id
                LEFT JOIN warehouses w ON t.warehouse_id = w.id
                LEFT JOIN users u ON t.created_by = u.id
                ORDER BY t.created_at DESC LIMIT 1000;
            """)
            fa_ms, fa_plan = _explain_exec_ms(cur, """
                SELECT e.id, e.name, COUNT(po.id) FROM employees e
                JOIN production_orders po ON po.cutter_name = e.name OR po.tailor_name = e.name
                WHERE e.status IN ('Active','active','نشط') OR e.status IS NULL
                GROUP BY e.id, e.name;
            """)
        assert "replace(" not in tb_plan.lower() and "replace(" not in gl_plan.lower(), "Legacy REPLACE join regression detected"
        assert ("Index Scan" in gl_plan or "Bitmap Index Scan" in gl_plan), f"GL query fell back to Seq Scan:\n{gl_plan}"
        assert "idx_inv_txns_tenant_created" in inv_plan, f"Inventory txns missed composite index:\n{inv_plan}"
        for lbl, ms in (("TB", tb_ms), ("GL", gl_ms), ("INV", inv_ms), ("FA", fa_ms)):
            assert ms < 150.0, f"{lbl} DB execution exceeded 150ms budget: {ms:.2f}ms"
        return f"m023_idx=10/10, no_replace=True, gl_idx=True, inv_idx=True, db_ms(TB={tb_ms:.1f},GL={gl_ms:.1f},INV={inv_ms:.1f},FA={fa_ms:.1f})"
    finally:
        _cleanup_perf_tenant()


def run_perf2_concurrent_api_sla_pool_and_memory_guard():
    """PERF2: Concurrent API burst (8 threads x 24 requests) proving 0% 5xx, SLA p95 < 3s, pool & RAM hygiene."""
    ctx = provision_dual_tenants(erp_app.test_client())
    endpoints = [
        "/api/reports/trial-balance", "/api/reports/balance-sheet",
        "/api/reports/income-statement", "/api/reports/general-ledger",
        "/api/factory/analytics", "/api/inventory/transactions",
    ]
    try:
        auth_headers = {"Authorization": ctx["A"]["headers"]["Authorization"]}
        tasks = [endpoints[i % len(endpoints)] for i in range(24)]

        def _hit(path):
            c = erp_app.test_client()
            t0 = time.perf_counter()
            r = c.get(path, headers=auth_headers)
            return path, r.status_code, (time.perf_counter() - t0) * 1000.0

        # Warm up cloud DB pool connections before steady-state SLA & RAM measurement
        with ThreadPoolExecutor(max_workers=8) as warm_pool:
            list(warm_pool.map(_hit, ["/api/inventory/transactions"] * 8))

        tracemalloc.start()
        mem_before, _ = tracemalloc.get_traced_memory()
        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(_hit, tasks))
            mem_after, mem_peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        err_5xx = [r for r in results if r[1] >= 500]
        non_200 = [r for r in results if r[1] != 200]
        assert not err_5xx, f"5xx SLA violation under concurrency: {err_5xx}"
        assert not non_200, f"Unexpected non-200 responses: {non_200}"

        latencies = sorted(r[2] for r in results)
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
        mem_delta_mb = max(0.0, (mem_after - mem_before) / (1024.0 * 1024.0))
        peak_mb = mem_peak / (1024.0 * 1024.0)

        with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SELECT COUNT(*) AS c FROM pg_stat_activity WHERE datname = current_database() AND state = 'idle in transaction';")
            leaked_tx = cur.fetchone()["c"]

        assert p95 < 3000.0, f"Heavy report p95 SLA exceeded 3000ms: {p95:.1f}ms"
        assert mem_delta_mb < 25.0, f"Suspected memory leak: delta={mem_delta_mb:.2f}MB"
        assert leaked_tx == 0, f"Leaked idle-in-transaction DB sessions: {leaked_tx}"
        return f"burst=24/24(200), 5xx=0, p95={p95:.0f}ms(<3000), ram_delta={mem_delta_mb:.2f}MB(peak={peak_mb:.1f}MB), leaked_tx=0"
    finally:
        cleanup_pentest_tenants(PENTEST_TIDS)
        assert_no_pentest_leftovers(PENTEST_TIDS)
