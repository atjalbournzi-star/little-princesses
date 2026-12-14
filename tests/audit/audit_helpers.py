# tests/audit/audit_helpers.py
# Dynamic fixture resolution, pre-flight zero-pollution guard, and deterministic cleanup

from decimal import Decimal
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import resolve_base_currency, to_dec
from services.pg.account_resolver import (
    resolve_cash_account_by_currency,
    resolve_bank_account_by_currency,
    resolve_sales_revenue_account,
    resolve_receivables_account,
    resolve_payables_account,
    resolve_inventory_account,
)

CORE_FINANCIAL_TABLES = (
    "journal_entries", "journal_entry_lines", "chart_of_accounts",
    "orders", "order_items", "purchases", "purchase_items",
    "payments", "inventory", "warehouse_stock", "inventory_transactions",
    "customers", "suppliers", "expenses", "expense_transactions", "employee_advances", "fixed_assets", "asset_depreciation_entries", "cheques", "bank_reconciliations", "bank_statement_lines",
)

OPERATIONAL_TABLES = (
    "fx_revaluation_runs", "tax_notes", "bank_statement_lines", "bank_reconciliations", "cheques", "asset_depreciation_entries", "fixed_assets", "journal_entry_lines", "journal_entries", "payments",
    "expense_transactions", "expenses",
    "payroll_items", "payroll_runs", "payroll", "employee_advances", "employees",
    "inventory_transactions", "stock_movements", "purchase_items", "purchases",
    "piece_rate_logs", "tailor_commissions", "quality_inspections",
    "order_stages", "production_orders", "order_items", "orders",
    "warehouse_stock", "product_variants", "inventory",
    "customers", "suppliers",
)


def existing_operational_tables(cur):
    cur.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name = ANY(%s);",
        (list(OPERATIONAL_TABLES),),
    )
    found = {r["table_name"] for r in cur.fetchall()}
    return [t for t in OPERATIONAL_TABLES if t in found]


def assert_zero_pollution(cur, label="Check", expected_idem_count=None, expected_coa_count=None, expected_periods_count=None):
    counts = {}
    for tbl in existing_operational_tables(cur):
        cur.execute(f"SELECT COUNT(*) AS c FROM public.{tbl};")
        counts[tbl] = int(cur.fetchone()["c"])
    dirty = {k: v for k, v in counts.items() if v != 0}
    assert not dirty, f"[{label}] Operational tables not clean: {dirty}"
    cur.execute("SELECT COALESCE(SUM(current_balance), 0) AS s FROM public.chart_of_accounts;")
    bal = Decimal(str(cur.fetchone()["s"]))
    assert bal == Decimal("0.0000"), f"[{label}] Expected SUM(current_balance)=0.0000, got {bal}"
    cur.execute("SELECT COALESCE(MAX(current_number), 0) AS m FROM public.number_sequences;")
    max_seq = int(cur.fetchone()["m"])
    assert max_seq == 0, f"[{label}] Expected MAX(current_number)=0, got {max_seq}"
    if expected_idem_count is not None:
        cur.execute("SELECT COUNT(*) AS c FROM public.idempotency_keys;")
        assert int(cur.fetchone()["c"]) == expected_idem_count, f"[{label}] idempotency_keys count changed"
    if expected_coa_count is not None:
        cur.execute("SELECT COUNT(*) AS c FROM public.chart_of_accounts;")
        assert int(cur.fetchone()["c"]) == expected_coa_count, f"[{label}] chart_of_accounts count changed"
    if expected_periods_count is not None:
        cur.execute("SELECT COUNT(*) AS c FROM public.fiscal_periods;")
        assert int(cur.fetchone()["c"]) == expected_periods_count, f"[{label}] fiscal_periods count changed"
    return counts


def snapshot_clean_state():
    with get_db_cursor(commit=False) as cur:
        assert_zero_pollution(cur, "Pre-flight")
        cur.execute("SELECT CURRENT_TIMESTAMP AS ts;")
        start_ts = cur.fetchone()["ts"]
        cur.execute("SELECT tenant_id, sequence_key, id, current_number, updated_at FROM public.number_sequences;")
        seq_rows = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT last_value, is_called FROM public.audit_logs_id_seq;")
        al_seq = dict(cur.fetchone())
        cur.execute("SELECT idempotency_key FROM public.idempotency_keys;")
        pre_idem = [r["idempotency_key"] for r in cur.fetchall()]
        cur.execute("SELECT id FROM public.chart_of_accounts;")
        pre_coa = [r["id"] for r in cur.fetchall()]
        cur.execute("SELECT period_key, is_locked, locked_by, locked_at, notes FROM public.fiscal_periods;")
        pre_periods = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT id FROM public.products;")
        pre_prods = [r["id"] for r in cur.fetchall()]
        cur.execute("SELECT id, account_id, is_active FROM public.warehouses;")
        pre_whs = [dict(r) for r in cur.fetchall()]
    return {
        "start_ts": start_ts, "seq_rows": seq_rows, "audit_seq": al_seq,
        "pre_idem_keys": pre_idem, "pre_coa_ids": pre_coa,
        "pre_periods": pre_periods, "pre_prod_ids": pre_prods, "pre_warehouses": pre_whs,
    }


def restore_clean_state(snap):
    import time, psycopg2
    from db_client import reset_pool
    for attempt in range(4):
        try:
            _restore_clean_state_once(snap)
            return
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            reset_pool()
            if attempt == 3:
                raise
            time.sleep(0.6 * (attempt + 1))


def _restore_clean_state_once(snap):
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            joined = ", ".join(f"public.{t}" for t in tbls)
            cur.execute(f"TRUNCATE TABLE {joined} RESTART IDENTITY CASCADE;")
        pre_prods = snap.get("pre_prod_ids") or []
        if pre_prods:
            cur.execute("DELETE FROM public.products WHERE NOT (id = ANY(%s));", (pre_prods,))
        else:
            cur.execute("DELETE FROM public.products;")
        pre_whs = snap.get("pre_warehouses") or []
        if pre_whs:
            for w in pre_whs:
                cur.execute("UPDATE public.warehouses SET account_id = %s, is_active = %s WHERE id = %s;", (w["account_id"], w["is_active"], w["id"]))
            cur.execute("DELETE FROM public.warehouses WHERE NOT (id = ANY(%s));", ([w["id"] for w in pre_whs],))
        pre_coa = snap.get("pre_coa_ids") or []
        if pre_coa:
            cur.execute("UPDATE public.chart_of_accounts SET parent_account_id = NULL WHERE NOT (id = ANY(%s));", (pre_coa,))
            cur.execute("DELETE FROM public.chart_of_accounts WHERE NOT (id = ANY(%s));", (pre_coa,))
        pre_periods = snap.get("pre_periods") or []
        if pre_periods:
            pkeys = [r["period_key"] for r in pre_periods]
            cur.execute("DELETE FROM public.fiscal_periods WHERE NOT (period_key = ANY(%s));", (pkeys,))
            for r in pre_periods:
                cur.execute(
                    "UPDATE public.fiscal_periods SET is_locked = %s, locked_by = %s, locked_at = %s, notes = %s WHERE period_key = %s;",
                    (r["is_locked"], r["locked_by"], r["locked_at"], r["notes"], r["period_key"]),
                )
        pre_keys = snap.get("pre_idem_keys") or []
        if pre_keys:
            cur.execute("DELETE FROM public.idempotency_keys WHERE NOT (idempotency_key = ANY(%s));", (pre_keys,))
        else:
            cur.execute("DELETE FROM public.idempotency_keys;")
        cur.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
        cur.execute("DELETE FROM public.audit_logs WHERE created_at >= %s;", (snap["start_ts"],))
        al = snap["audit_seq"]
        cur.execute("SELECT setval('public.audit_logs_id_seq', %s, %s);", (al["last_value"], al["is_called"]))
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")
        pre_seq_pairs = [f"{r['tenant_id']}::{r['sequence_key']}" for r in snap["seq_rows"]]
        if pre_seq_pairs:
            cur.execute(
                "DELETE FROM public.number_sequences WHERE NOT ((tenant_id || '::' || sequence_key) = ANY(%s));",
                (pre_seq_pairs,),
            )
        for r in snap["seq_rows"]:
            cur.execute(
                "UPDATE public.number_sequences SET current_number = %s, updated_at = %s "
                "WHERE tenant_id = %s AND sequence_key = %s;",
                (r["current_number"], r["updated_at"], r["tenant_id"], r["sequence_key"]),
            )


def get_live_fixtures(cur):
    cur.execute("SELECT id, username, role FROM public.users ORDER BY id ASC LIMIT 1;")
    user = dict(cur.fetchone())
    cur.execute("SELECT id, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
    wh = dict(cur.fetchone())
    base_curr = resolve_base_currency(cur)
    cur.execute(
        "SELECT id, account_code FROM public.chart_of_accounts "
        "WHERE is_group = TRUE AND (account_type ILIKE '%ملكية%' OR account_type ILIKE '%equity%') "
        "ORDER BY level DESC, account_code DESC LIMIT 1;"
    )
    eq_parent = dict(cur.fetchone())
    return {
        "user": user,
        "user_id": user["id"],
        "warehouse_id": wh["id"],
        "warehouse_acc": wh.get("account_id") or resolve_inventory_account(cur, wh["id"]),
        "base_curr": base_curr,
        "cash_acc": resolve_cash_account_by_currency(cur, base_curr),
        "bank_acc": resolve_bank_account_by_currency(cur, base_curr),
        "rev_acc": resolve_sales_revenue_account(cur),
        "ar_acc": resolve_receivables_account(cur),
        "ap_acc": resolve_payables_account(cur),
        "equity_parent_id": eq_parent["id"],
        "equity_parent_code": eq_parent["account_code"],
    }

def clean_operational_tables():
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")


def get_account_balance(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return to_dec(cur.fetchone()["current_balance"])


def expect_guard_error(fn, label, exc_type=Exception, prefix="GUARD FAILURE"):
    try:
        fn()
    except exc_type as exc:
        return True, f"blocked: {str(exc)[:75]}"
    return False, f"{prefix}: {label} was NOT blocked!"
