# tests/audit/test_scale1_partitioning_benchmark.py
# Wave SCALE1 Permanent Check #67: Partitioned Retention, Hard Denylist, MV Security Barrier,
# Read Isolation & 8-Query EXPLAIN (ANALYZE, BUFFERS) Plan Regression Guard (<= 200L, ZERO_POLLUTION=True)

from datetime import date, timedelta
import os
import psycopg2
from psycopg2.extras import execute_values

from db_client import get_db_cursor
from services.pg.pg_read_isolation import get_read_isolation_stats, reporting_read_cursor
from services.pg.pg_reporting_views import MANAGED_MVS

BENCH_TENANT = "TENANT-SCALE1-BENCH"
SLA_MS = float(os.getenv("SCALE1_SLA_MS", "150" if os.getenv("CI") else "60"))
BIG_TABLES = {"journal_entry_lines", "journal_entries", "orders", "inventory_transactions", "audit_logs", "warehouse_stock"}
TUNED_TABLES = ("orders", "production_orders", "warehouse_stock", "chart_of_accounts", "customers", "suppliers", "number_sequences")


def _walk_plan(node: dict, seq_hits: list, idx_hits: list):
    ntype = str(node.get("Node Type") or "")
    rel = str(node.get("Relation Name") or "")
    if ntype == "Seq Scan" and rel in BIG_TABLES:
        seq_hits.append(rel)
    if "Index" in ntype:
        idx_hits.append(f"{ntype}:{node.get('Index Name') or rel}")
    for child in node.get("Plans") or ():
        _walk_plan(child, seq_hits, idx_hits)


def _clone_tenant_row(cur, tid: str):
    cur.execute("SELECT * FROM public.tenants ORDER BY id ASC LIMIT 1;")
    base = dict(cur.fetchone())
    base["id"] = tid
    if "slug" in base:
        base["slug"] = "scale1-bench"
    if "subdomain" in base:
        base["subdomain"] = "scale1-bench"
    if "name" in base:
        base["name"] = "Scale1 Benchmark Tenant"
    if "code" in base and base["code"]:
        base["code"] = "SCALE1"
    cols = list(base.keys())
    ph = ", ".join(["%s"] * len(cols))
    cur.execute(f"INSERT INTO public.tenants ({', '.join(cols)}) VALUES ({ph}) ON CONFLICT (id) DO NOTHING;", [base[c] for c in cols])


def _seed_scale_dataset(cur, tid: str) -> dict:
    _clone_tenant_row(cur, tid)
    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
    cur.execute(
        "INSERT INTO public.currencies (code, name, symbol, exchange_rate, is_base, tenant_id) "
        "VALUES ('YER', 'Yemeni Rial', 'YR', 1.0000, TRUE, %s) ON CONFLICT (tenant_id, code) DO NOTHING;", (tid,)
    )
    whs = [(f"S1-WH-{i:02d}", f"S1-WH-{i:02d}", f"Scale WH {i}", "Sanaa", True, tid) for i in range(1, 11)]
    execute_values(cur, "INSERT INTO public.warehouses (id, code, name, location, is_active, tenant_id) VALUES %s ON CONFLICT DO NOTHING;", whs)
    accts = [(f"S1-ACC-{i:03d}", f"9{i:03d}", f"Scale Acct {i}", "Assets" if i % 2 else "Revenue", "Cash" if i % 2 else "Sales", "Debit" if i % 2 else "Credit", False, True, True, "YER", tid) for i in range(1, 21)]
    execute_values(cur, "INSERT INTO public.chart_of_accounts (id, account_code, account_name, account_type, account_category, normal_balance, is_group, is_postable, is_active, currency, tenant_id) VALUES %s ON CONFLICT DO NOTHING;", accts)
    custs = [(f"S1-CUST-{i:03d}", f"Scale Cust {i}", f"7799{i:05d}", "Active", tid, 30) for i in range(1, 101)]
    execute_values(cur, "INSERT INTO public.customers (id, name, phone, status, tenant_id, payment_terms_days) VALUES %s ON CONFLICT DO NOTHING;", custs)
    invs = [(f"S1-INV-{i:03d}", f"S1-SKU-{i:03d}", f"Scale Item {i}", "fabric", "meter", 100, 10, "Active", tid) for i in range(1, 51)]
    execute_values(cur, "INSERT INTO public.inventory (id, item_code, name, type, unit, quantity, unit_cost, status, tenant_id) VALUES %s ON CONFLICT DO NOTHING;", invs)
    ws_rows = [(f"S1-WS-{w:02d}-{i:03d}", f"S1-WH-{w:02d}", f"S1-INV-{i:03d}", 50, 0, tid) for w in range(1, 11) for i in range(1, 31)]
    execute_values(cur, "INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, tenant_id) VALUES %s ON CONFLICT DO NOTHING;", ws_rows)

    cur.execute("INSERT INTO public.fiscal_periods (period_key, start_date, end_date, is_locked, tenant_id) VALUES ('S1-2022-2025', DATE '2022-01-01', DATE '2025-12-31', FALSE, %s) ON CONFLICT DO NOTHING;", (tid,))
    base_d = date(2022, 1, 1)
    je_rows, jel_rows = [], []
    for i in range(1, 2001):
        dt = base_d + timedelta(days=(i % 1460))
        a_deb, a_crd = f"S1-ACC-{(i % 10) * 2 + 1:03d}", f"S1-ACC-{(i % 10) * 2 + 2:03d}"
        je_rows.append((f"S1-JE-{i:05d}", f"S1JV-{i:05d}", dt, "Scale1 Bench", a_deb, a_crd, 100, "YER", 1, 100, 100, "Posted", tid))
        jel_rows.append((f"S1-JL-{i:05d}-D", f"S1-JE-{i:05d}", a_deb, 100, 0, 100, 0, tid))
        jel_rows.append((f"S1-JL-{i:05d}-C", f"S1-JE-{i:05d}", a_crd, 0, 100, 0, 100, tid))
    execute_values(cur, "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, currency, exchange_rate, total_amount, base_amount, status, tenant_id) VALUES %s;", je_rows, page_size=500)
    execute_values(cur, "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base, tenant_id) VALUES %s;", jel_rows, page_size=1000)

    ord_rows = []
    for i in range(1, 2001):
        dt = base_d + timedelta(days=(i % 1460))
        ord_rows.append((f"S1-ORD-{i:05d}", f"S1O-{i:05d}", f"S1-CUST-{(i % 100) + 1:03d}", 1, dt, dt + timedelta(days=30), "YER", 1, 250, 0, 0, 250, 50, 250, "Delivered", "Delivered", tid))
    execute_values(cur, "INSERT INTO public.orders (id, order_no, customer_id, quantity, order_date, due_date, currency, exchange_rate, subtotal, discount, tax, total_amount, paid_amount, base_amount, status, production_status, tenant_id) VALUES %s;", ord_rows, page_size=500)

    it_rows = [(f"S1-IT-{i:05d}", f"S1-INV-{(i % 50) + 1:03d}", f"S1-WH-{(i % 10) + 1:02d}", "IN", 2, 10, "SCALE1", f"S1-REF-{i:05d}", date.today(), tid) for i in range(1, 2001)]
    execute_values(cur, "INSERT INTO public.inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, transaction_date, tenant_id) VALUES %s;", it_rows, page_size=500)

    al_rows = [("SCALE1", f"S1-ENT-{i:04d}", "BENCH_EVENT", f"S1-DOC-{i:04d}", "Scale1 audit chain row", tid) for i in range(1, 601)]
    execute_values(cur, "INSERT INTO public.audit_logs (entity_type, entity_id, action, document_no, details, tenant_id) VALUES %s;", al_rows, page_size=300)

    for tbl in ("journal_entries", "journal_entry_lines", "orders", "inventory_transactions", "audit_logs", "warehouse_stock"):
        cur.execute(f"ANALYZE public.{tbl};")
    return {"total_rows": len(je_rows) + len(jel_rows) + len(ord_rows) + len(it_rows) + len(al_rows) + len(ws_rows)}


def _verify_retention_and_security(cur, tid: str):
    cur.execute("SELECT public.fn_ensure_retention_partitions(3);")
    cur.execute(
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity FROM pg_inherits inh "
        "JOIN pg_class c ON c.oid = inh.inhrelid WHERE inh.inhparent = 'public.data_retention_archive'::regclass;"
    )
    parts = cur.fetchall()
    assert len(parts) >= 5, f"Expected default + current + 3 future partitions, got {len(parts)}"
    assert all(p["relrowsecurity"] and p["relforcerowsecurity"] for p in parts), f"Partition missing FORCE RLS: {parts}"

    for bad_tbl in ("public.journal_entry_lines", "public.audit_logs"):
        cur.execute("SAVEPOINT sp_deny;")
        try:
            cur.execute("SELECT * FROM public.fn_run_retention_maintenance(%s, %s, 10, 30, FALSE);", (tid, bad_tbl))
            raise AssertionError(f"Hard Denylist failed to block {bad_tbl}!")
        except psycopg2.Error as exc:
            assert "SCALE1_IMMUTABLE_TABLE_DENIED" in str(exc), f"Unexpected error for {bad_tbl}: {exc}"
            cur.execute("ROLLBACK TO SAVEPOINT sp_deny;")

    exp_rows = [(f"S1-IDEMP-{i:02d}", "/api/v1/orders", f"s1-req-hash-{i:02d}", "completed", tid) for i in range(1, 16)]
    execute_values(cur, "INSERT INTO public.idempotency_keys (idempotency_key, endpoint, request_hash, state, tenant_id, created_at) VALUES %s;", exp_rows, template="(%s, %s, %s, %s, %s, CURRENT_TIMESTAMP - interval '120 days')")
    cur.execute("SELECT archived_count, deleted_count FROM public.fn_run_retention_maintenance(%s, 'public.idempotency_keys', 10, 90, FALSE);", (tid,))
    res = cur.fetchone()
    assert int(res["archived_count"]) == 10 and int(res["deleted_count"]) == 10, f"Bounded batch mismatch: {dict(res)}"
    cur.execute("SELECT COUNT(*) AS rem FROM public.idempotency_keys WHERE tenant_id = %s;", (tid,))
    assert int(cur.fetchone()["rem"]) == 5, "Expected 5 remaining idempotency_keys after batch=10"

    cur.execute("SAVEPOINT sp_mv_sec;")
    cur.execute("SET LOCAL ROLE lp_app_tenant;")
    cur.execute("SELECT set_config('app.current_tenant_id', '', true);")
    cur.execute("SELECT COUNT(*) AS cnt FROM public.v_scale1_daily_sales_kpi;")
    assert int(cur.fetchone()["cnt"]) == 0, "Security-barrier view failed to fail-closed when tenant_id empty"
    for mv in MANAGED_MVS:
        cur.execute("SAVEPOINT sp_mv_deny;")
        try:
            cur.execute(f"SELECT 1 FROM public.{mv} LIMIT 1;")
            raise AssertionError(f"Direct MV access unexpectedly allowed for lp_app_tenant: {mv}")
        except psycopg2.Error as exc:
            assert exc.pgcode == "42501", f"Expected 42501 on {mv}, got {exc.pgcode}"
            cur.execute("ROLLBACK TO SAVEPOINT sp_mv_deny;")
    cur.execute("ROLLBACK TO SAVEPOINT sp_mv_sec;")


def _verify_8_explain_plans(cur, tid: str) -> tuple[int, float]:
    queries = (
        ("TrialBalance", "SELECT l.account_id, SUM(l.debit_base), SUM(l.credit_base) FROM public.journal_entry_lines l JOIN public.journal_entries j ON j.id = l.entry_id WHERE j.tenant_id = %s AND l.tenant_id = %s AND j.status = 'Posted' AND j.entry_date BETWEEN DATE '2025-11-01' AND DATE '2025-11-30' GROUP BY l.account_id;", (tid, tid)),
        ("CustomerStatement", "SELECT order_no, order_date, total_amount, base_amount FROM public.orders WHERE tenant_id = %s AND customer_id = 'S1-CUST-005' ORDER BY order_date DESC LIMIT 50;", (tid,)),
        ("InventoryValuation", "SELECT inventory_id, SUM(quantity), SUM(total_cost) FROM public.inventory_transactions WHERE tenant_id = %s AND warehouse_id = 'S1-WH-01' AND inventory_id = 'S1-INV-001' GROUP BY inventory_id;", (tid,)),
        ("OrdersGrid", "SELECT id, order_no, customer_id, total_amount FROM public.orders WHERE tenant_id = %s ORDER BY order_date DESC, created_at DESC LIMIT 50;", (tid,)),
        ("StockLookup", "SELECT quantity, reserved_qty, available_qty FROM public.warehouse_stock WHERE tenant_id = %s AND warehouse_id = 'S1-WH-01' AND inventory_id = 'S1-INV-005';", (tid,)),
        ("AuditChain", "SELECT chain_seq, prev_hash, row_hash FROM public.audit_logs WHERE tenant_id = %s AND chain_seq IS NOT NULL ORDER BY chain_seq DESC LIMIT 50;", (tid,)),
        ("ARAging", "SELECT customer_id, SUM(base_amount) FROM public.orders WHERE tenant_id = %s AND due_date BETWEEN DATE '2025-10-01' AND DATE '2025-10-31' GROUP BY customer_id;", (tid,)),
        ("DashboardKPIs", "SELECT COUNT(*), COALESCE(SUM(base_amount), 0) FROM public.orders WHERE tenant_id = %s AND order_date BETWEEN DATE '2025-12-01' AND DATE '2025-12-31';", (tid,)),
    )
    cur.execute("SAVEPOINT sp_plans;")
    cur.execute("SET LOCAL ROLE lp_app_tenant;")
    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
    max_ms = 0.0
    for name, sql, params in queries:
        cur.execute(sql, params)
        cur.fetchall()
        cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}", params)
        plan_json = cur.fetchone()["QUERY PLAN"][0]
        exec_ms = float(plan_json["Execution Time"])
        max_ms = max(max_ms, exec_ms)
        seq_hits, idx_hits = [], []
        _walk_plan(plan_json["Plan"], seq_hits, idx_hits)
        assert not seq_hits, f"SCALE1 plan regression [{name}]: Seq Scan on {seq_hits}"
        assert idx_hits, f"SCALE1 plan regression [{name}]: no Index scan used"
        assert exec_ms <= SLA_MS, f"SCALE1 SLA exceeded [{name}]: {exec_ms:.2f}ms > {SLA_MS}ms"
    cur.execute("ROLLBACK TO SAVEPOINT sp_plans;")
    return len(queries), max_ms


def run_scale1_long_term_partitioning_and_benchmark():
    with reporting_read_cursor(timeout_ms=5000) as rcur:
        rcur.execute("SELECT current_setting('transaction_read_only') AS ro, current_setting('statement_timeout') AS st;")
        rinfo = rcur.fetchone()
        assert str(rinfo["ro"]).lower() == "on", f"Read isolation failed: {rinfo}"
    iso_stats = get_read_isolation_stats()
    assert iso_stats["active_reports"] == 0, f"Read isolation semaphore leak: {iso_stats}"

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT relname, array_to_string(reloptions, ',') AS opts FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relname = ANY(%s);", (list(TUNED_TABLES),))
        tuned = {r["relname"]: str(r["opts"] or "") for r in cur.fetchall()}
        missing_ff = [t for t in TUNED_TABLES if "fillfactor=" not in tuned.get(t, "")]
        assert not missing_ff, f"Missing fillfactor tuning on: {missing_ff}"

        seed_meta = _seed_scale_dataset(cur, BENCH_TENANT)
        _verify_retention_and_security(cur, BENCH_TENANT)
        q_cnt, max_ms = _verify_8_explain_plans(cur, BENCH_TENANT)

    return f"SCALE1_PASS (rows={seed_meta['total_rows']}, plans={q_cnt}/8_idx_no_seq, max_ms={max_ms:.1f}<={SLA_MS:.0f}, denylist+batch+mv_lock=OK, ZERO_POLLUTION=True)"
