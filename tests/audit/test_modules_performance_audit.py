# tests/audit/test_modules_performance_audit.py
# Wave 13A Permanent All-Modules Performance & Composite RLS Index Gate (PERF3)
# Architectural Standards: Strictly <= 220 lines per file

import importlib.util
import re
import sys
from pathlib import Path
from flask import g
from psycopg2.extras import execute_values

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import db_client
from app import app as erp_app
from services.pg.pg_tenant_provisioning import provision_tenant_atomic
from services.pg.pg_dashboard import get_dashboard_stats
from services.pg.pg_quality_dashboard import get_quality_dashboard_pg, get_quality_summary
from services.pg.pg_quality_intelligence import get_quality_intelligence
from services.pg.pg_customer_meta import get_customer_portal_metadata
from services.pg.pg_customer_stats import get_customer_kpi_stats
from services.pg.pg_customers import get_customers
from services.pg.pg_vouchers_query import get_vouchers
from services.pg.pg_purchases import get_purchases
from services.pg.pg_employees import get_employees
from services.security.tenant_context import tenant_scope
from tests.audit.test_performance_audit import PERF_TID, _cleanup_perf_tenant, _explain_exec_ms

_MKT_DB_MOD = None


def _load_marketing_db():
    global _MKT_DB_MOD
    if _MKT_DB_MOD is None:
        mkt_dir = str(_ROOT / "services" / "marketing-growth")
        added = mkt_dir not in sys.path
        if added:
            sys.path.insert(0, mkt_dir)
        try:
            spec = importlib.util.spec_from_file_location("lp_marketing_db_perf3", str(Path(mkt_dir) / "db.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _MKT_DB_MOD = mod
        finally:
            if added and mkt_dir in sys.path:
                sys.path.remove(mkt_dir)
    return _MKT_DB_MOD


def _expected_m024_indexes():
    sql = (_ROOT / "migrations" / "024_wave13_modules_rls_composite_indexes.sql").read_text(encoding="utf-8")
    return set(re.findall(r"CREATE INDEX IF NOT EXISTS\s+(\w+)", sql))


def _seed_modules_dataset(cur, base_date, wh_id, acc_id):
    custs = [(f"CUST-P3-{i:03d}", f"Perf Customer {i:03d}", f"770000{i:03d}", "VIP" if i % 3 == 0 else "دائم", "Active", PERF_TID) for i in range(1, 31)]
    execute_values(cur, "INSERT INTO public.customers (id,name,phone,category,status,tenant_id) VALUES %s;", custs)

    ords = [(f"ORD-P3-{i:03d}", f"ON-P3-{i:03d}", f"CUST-P3-{((i - 1) % 30) + 1:03d}", "YER", base_date, 5000.0, 2000.0, "Confirmed", PERF_TID) for i in range(1, 41)]
    execute_values(cur, "INSERT INTO public.orders (id,order_no,customer_id,currency,order_date,total_amount,paid_amount,status,tenant_id) VALUES %s;", ords)

    purs = [(f"PUR-P3-{i:03d}", f"PINV-P3-{i:03d}", f"Supplier {(i % 5) + 1}", "YER", base_date, 1200.0, wh_id, PERF_TID) for i in range(1, 26)]
    execute_values(cur, "INSERT INTO public.purchases (id,invoice_no,supplier_name,currency,invoice_date,original_amount,warehouse_id,tenant_id) VALUES %s;", purs)
    p_items = [(f"PITM-P3-{i:03d}", f"PUR-P3-{i:03d}", "Turkish Taffeta", "متر", 10.0, 120.0, 1200.0, PERF_TID) for i in range(1, 26)]
    execute_values(cur, "INSERT INTO public.purchase_items (id,purchase_id,item_name,unit,quantity,unit_price,total_price,tenant_id) VALUES %s;", p_items)

    pays = [(f"PAY-P3-{i:03d}", f"VCH-P3-{i:03d}", "Receipt", 500.0, "YER", 500.0, "نقد (كاش)", acc_id, f"CUST-P3-{((i - 1) % 30) + 1:03d}", base_date, PERF_TID) for i in range(1, 26)]
    execute_values(cur, "INSERT INTO public.payments (id,payment_no,payment_type,amount,currency,base_amount,payment_method,account_id,customer_id,date,tenant_id) VALUES %s;", pays)

    exps = [(f"EXP-P3-{i:03d}", f"EXN-P3-{i:03d}", "Utilities", 300.0, "YER", 300.0, "نقد (كاش)", acc_id, base_date, PERF_TID) for i in range(1, 16)]
    execute_values(cur, "INSERT INTO public.expenses (id,expense_no,category,amount,currency,base_amount,payment_method,account_id,date,tenant_id) VALUES %s;", exps)

    emps = [(f"EMP-P3-{i:03d}", f"Artisan {i:02d}", "Tailor", "YER", "Active", PERF_TID) for i in range(1, 16)]
    execute_values(cur, "INSERT INTO public.employees (id,name,role,currency,status,tenant_id) VALUES %s;", emps)

    qi = [(f"QI-P3-{i:03d}", "PASS" if i % 4 else "FAIL", PERF_TID) for i in range(1, 25)]
    execute_values(cur, "INSERT INTO public.quality_inspections (id,inspection_result,tenant_id) VALUES %s;", qi)
    qd = [(f"QD-P3-{i:03d}", "Stitching", 50.0, PERF_TID) for i in range(1, 11)]
    execute_values(cur, "INSERT INTO public.quality_defects (id,defect_type,rework_cost,tenant_id) VALUES %s;", qd)

    camps = [(f"CMP-P3-{i:02d}", f"Eid Campaign {i}", "Instagram", "Active", PERF_TID) for i in range(1, 6)]
    execute_values(cur, "INSERT INTO marketing.campaigns (campaign_id,campaign_name,platform,status,tenant_id) VALUES %s;", camps)
    cnts = [(f"CNT-P3-{i:02d}", "Instagram", f"CMP-P3-{((i - 1) % 5) + 1:02d}", "Published", PERF_TID) for i in range(1, 11)]
    execute_values(cur, "INSERT INTO marketing.content (content_id,platform,campaign_id,status,tenant_id) VALUES %s;", cnts)
    cmet = [(f"CNT-P3-{i:02d}", PERF_TID) for i in range(1, 11) for _ in range(2)]
    execute_values(cur, "INSERT INTO marketing.content_metrics (content_id,tenant_id) VALUES %s;", cmet)
    convs = [(f"CNV-P3-{i:02d}", "Instagram", f"CUST-P3-{i:03d}", "Open", PERF_TID) for i in range(1, 9)]
    execute_values(cur, "INSERT INTO marketing.conversations (conversation_id,platform,customer_id,status,tenant_id) VALUES %s;", convs)
    msgs = [(f"MSG-P3-{i:02d}-{j}", f"CNV-P3-{i:02d}", f"Hello {j}", PERF_TID) for i in range(1, 9) for j in (1, 2)]
    execute_values(cur, "INSERT INTO marketing.messages (message_id,conversation_id,text,tenant_id) VALUES %s;", msgs)


def run_perf3_all_modules_indexes_and_single_trip():
    """PERF3: Verifies 33/33 Migration 024 RLS indexes, <150ms EXPLAIN across 7 modules & batched reads."""
    expected_idx = _expected_m024_indexes()
    assert len(expected_idx) == 33, f"Expected 33 Migration 024 indexes, found {len(expected_idx)}"
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname IN ('public','marketing','studio') AND indexname = ANY(%s);",
            (list(expected_idx),),
        )
        found = {r["indexname"] for r in cur.fetchall()}
    missing = expected_idx - found
    assert not missing, f"Missing Migration 024 composite RLS indexes: {sorted(missing)}"

    _cleanup_perf_tenant()
    try:
        provision_tenant_atomic({
            "tenant_id": PERF_TID, "name": "Perf3 Modules Atelier", "subdomain": "perf3-modules-01",
            "currency": "YER", "admin_username": "admin", "admin_password": "PerfPass#2026",
        }, actor_id="PERF3-GATE")

        with db_client.get_db_cursor(commit=True, tenant_id=PERF_TID) as cur:
            cur.execute("SELECT id FROM public.chart_of_accounts WHERE (is_group = FALSE OR is_group IS NULL) ORDER BY account_code LIMIT 1;")
            acc_id = cur.fetchone()["id"]
            cur.execute("SELECT id FROM public.warehouses LIMIT 1;")
            wh_id = cur.fetchone()["id"]
            cur.execute("SELECT start_date FROM public.fiscal_periods WHERE is_locked = FALSE ORDER BY start_date ASC LIMIT 1;")
            fp = cur.fetchone()
            base_date = str(fp["start_date"]) if fp else "2026-06-15"
            _seed_modules_dataset(cur, base_date, wh_id, acc_id)

        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute(
                "ANALYZE public.customers, public.orders, public.purchases, public.purchase_items, "
                "public.payments, public.expenses, public.employees, public.quality_inspections, "
                "public.quality_defects, marketing.content, marketing.content_metrics, marketing.conversations, marketing.messages;"
            )

        with db_client.get_db_cursor(commit=False, tenant_id=PERF_TID) as cur:
            crm_ms, _ = _explain_exec_ms(cur, "SELECT id, name FROM public.customers WHERE id != 'CUST-GENERAL' ORDER BY created_at DESC;")
            vch_ms, _ = _explain_exec_ms(cur, "SELECT id, payment_no FROM public.payments ORDER BY created_at DESC LIMIT 50;")
            pur_ms, _ = _explain_exec_ms(cur, "SELECT p.id, COUNT(pi.id) FROM public.purchases p LEFT JOIN public.purchase_items pi ON pi.purchase_id = p.id GROUP BY p.id;")
            qlt_ms, _ = _explain_exec_ms(cur, "SELECT (SELECT COUNT(*) FROM public.quality_inspections), (SELECT COUNT(*) FROM public.quality_defects);")
            emp_ms, _ = _explain_exec_ms(cur, "SELECT e.id, e.name FROM public.employees e ORDER BY e.created_at DESC;")
            mkt_ms, _ = _explain_exec_ms(cur, "SELECT content_id, COUNT(*) FROM marketing.content_metrics WHERE content_id = ANY(%s) GROUP BY content_id;", ([f"CNT-P3-{i:02d}" for i in range(1, 11)],))

        for lbl, ms in (("CRM", crm_ms), ("VCH", vch_ms), ("PUR", pur_ms), ("QLT", qlt_ms), ("EMP", emp_ms), ("MKT", mkt_ms)):
            assert ms < 150.0, f"{lbl} DB execution exceeded 150ms budget: {ms:.2f}ms"

        mkt_db = _load_marketing_db()
        with erp_app.test_request_context():
            g.tenant_id = PERF_TID
            with tenant_scope(PERF_TID):
                dash = get_dashboard_stats()
                q_dash = get_quality_dashboard_pg()
                q_sum = get_quality_summary()
                q_int = get_quality_intelligence("summary")
                c_meta = get_customer_portal_metadata()
                c_kpi = get_customer_kpi_stats()
                custs = get_customers()
                vchs = get_vouchers({"limit": 50})
                purs = get_purchases()
                emps = get_employees()
                m_cnt = mkt_db.fetch_marketing_with_children(
                    "SELECT content_id, platform FROM marketing.content ORDER BY created_at DESC;",
                    "SELECT content_id FROM marketing.content_metrics WHERE content_id = %s;",
                    "content_id", "metrics_history",
                )
                m_cnv = mkt_db.fetch_marketing_with_children(
                    "SELECT conversation_id, platform FROM marketing.conversations ORDER BY created_at DESC;",
                    "SELECT message_id, conversation_id FROM marketing.messages WHERE conversation_id = %s;",
                    "conversation_id", "messages",
                )

        assert dash["customersCount"] == 30 and dash["ordersCount"] == 40 and dash["purchasesCount"] == 25, f"Dashboard mismatch: {dash}"
        assert q_dash["total_inspections"] == 24 and q_dash["total_defects"] == 10 and q_sum["totalInspections"] == 24, "Quality dashboard mismatch"
        assert q_int["total_inspections"] == 24 and q_int["total_defects"] == 10, "Quality intelligence mismatch"
        assert len(c_meta["categories"]) >= 3 and c_kpi["total_customers"] == 30, "CRM meta/KPI mismatch"
        assert len(custs) == 30 and len(vchs) >= 25 and len(purs) == 25 and len(emps) == 15, "Entity list count mismatch"
        assert all(len(p.get("items") or []) == 1 for p in purs), "Purchase items CTE hydration mismatch"
        assert len(m_cnt) == 10 and all(len(r["metrics_history"]) == 2 for r in m_cnt), "Marketing content batching mismatch"
        assert len(m_cnv) == 8 and all(len(r["messages"]) == 2 for r in m_cnv), "Marketing conversations batching mismatch"

        return (
            f"m024_idx=33/33, 7mod_ok=True, mkt_batch=True, "
            f"db_ms(CRM={crm_ms:.1f},VCH={vch_ms:.1f},PUR={pur_ms:.1f},QLT={qlt_ms:.1f},EMP={emp_ms:.1f},MKT={mkt_ms:.1f})"
        )
    finally:
        _cleanup_perf_tenant()


if __name__ == "__main__":
    from tests.audit.audit_helpers import snapshot_clean_state, assert_zero_pollution
    snap = snapshot_clean_state()
    res = run_perf3_all_modules_indexes_and_single_trip()
    print(f"[PASS] PERF3 | {res}", flush=True)
    with db_client.get_db_cursor(commit=False) as cur:
        cnts = assert_zero_pollution(
            cur, "PERF3-standalone",
            expected_idem_count=len(snap["pre_idem_keys"]),
            expected_coa_count=len(snap["pre_coa_ids"]),
            expected_periods_count=len(snap["pre_periods"]),
        )
    print(f"[ZERO_POLLUTION_PROOF] ZERO_POLLUTION=True | counts_sum={sum(cnts.values())} | coa={len(snap['pre_coa_ids'])} | periods={len(snap['pre_periods'])}", flush=True)
