# tests/audit/test_precision_and_constraints.py
# T1: Numeric Precision & 100/3 Repeating Decimals
# T2: Referential Integrity (Orphan Prevention & Hard-Delete Blocking)
# T3: Double-Entry Balance Break Attempts (Direct SQL & Tampered API)

import datetime
from contextlib import contextmanager
from decimal import Decimal
import psycopg2
from app import app
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import allocate_exact
import services.pg.pg_purchases_write as mod_pw
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import CORE_FINANCIAL_TABLES, get_live_fixtures


def _expect_db_error(cur, sp_name, sql, params=()):
    cur.execute(f"SAVEPOINT {sp_name};")
    blocked = False
    err_name = ""
    try:
        cur.execute(sql, params)
    except psycopg2.Error as exc:
        blocked = True
        err_name = type(exc).__name__
    finally:
        cur.execute(f"ROLLBACK TO SAVEPOINT {sp_name};")
    return blocked, err_name


def run_t1_precision_and_repeating_decimals():
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT table_name, column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' AND data_type IN ('real', 'double precision');"
        )
        floats = cur.fetchall()
        assert len(floats) == 0, f"Found float columns: {floats}"

        cur.execute(
            "SELECT table_name, column_name, numeric_precision, numeric_scale "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public' AND data_type = 'numeric' "
            "AND table_name = ANY(%s) "
            "AND (numeric_precision IS NULL OR numeric_scale IS NULL OR numeric_scale < 4);",
            (list(CORE_FINANCIAL_TABLES),),
        )
        weak = cur.fetchall()
        assert len(weak) == 0, f"Found weak numeric columns: {weak}"

        shares = allocate_exact(Decimal("100.0000"), [1, 1, 1])
        assert shares == [Decimal("33.3333"), Decimal("33.3333"), Decimal("33.3334")]
        assert sum(shares) == Decimal("100.0000")

        fx = get_live_fixtures(cur)
        cur.execute("SAVEPOINT sp_t1;")
        @contextmanager
        def sb_cur(commit=True):
            yield cur
        orig_cur = mod_pw.get_db_cursor
        mod_pw.get_db_cursor = sb_cur
        try:
            pur = mod_pw.add_purchase({
                "supplier_name": "Audit 100/3 Supplier", "supplier_phone": "778880001",
                "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
                "discount": "33.3333", "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
                "items": [
                    {"item_name": "Audit Silk 1", "unit": "متر", "qty": 1, "cost": "33.3333", "total_price": "33.3333"},
                    {"item_name": "Audit Silk 2", "unit": "متر", "qty": 1, "cost": "33.3333", "total_price": "33.3333"},
                    {"item_name": "Audit Silk 3", "unit": "متر", "qty": 1, "cost": "33.3334", "total_price": "33.3334"},
                ],
            })
            cur.execute("SELECT grand_total_yer FROM public.purchases WHERE id = %s;", (pur["id"],))
            hdr_net = Decimal(str(cur.fetchone()["grand_total_yer"]))
            cur.execute("SELECT SUM(total_price) AS s FROM public.purchase_items WHERE purchase_id = %s;", (pur["id"],))
            pi_sum = Decimal(str(cur.fetchone()["s"]))
            cur.execute("SELECT SUM(total_cost) AS s FROM public.stock_movements WHERE reference_id = %s;", (pur["id"],))
            sm_sum = Decimal(str(cur.fetchone()["s"]))
            cur.execute(
                "SELECT COALESCE(SUM(l.debit_base), 0) AS dr, COALESCE(SUM(l.credit_base), 0) AS cr "
                "FROM public.journal_entry_lines l JOIN public.journal_entries j ON l.entry_id = j.id "
                "WHERE j.ref_id = %s;", (pur["id"],),
            )
            jr = cur.fetchone()
            assert pi_sum == Decimal("100.0000") and hdr_net == Decimal("66.6667")
            assert sm_sum == hdr_net and Decimal(str(jr["dr"])) == hdr_net and Decimal(str(jr["cr"])) == hdr_net
        finally:
            mod_pw.get_db_cursor = orig_cur
            cur.execute("ROLLBACK TO SAVEPOINT sp_t1;")
            cur.connection.rollback()
    return f"floats=0, weak_core_numeric=0, 100/3_split={shares}, net={hdr_net}=stock=jv"


def run_t2_orphans_and_hard_delete_block():
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        cur.execute("SAVEPOINT sp_t2_master;")
        try:
            checks = {}
            checks["orphan_jv_line"], _ = _expect_db_error(
                cur, "sp_o1",
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('O-JVL', 'NO-SUCH-JV', %s, 10, 0, 10, 0);", (fx["cash_acc"],),
            )
            checks["orphan_order"], _ = _expect_db_error(
                cur, "sp_o2",
                "INSERT INTO public.orders (id, order_no, customer_id, order_date, currency, exchange_rate, total_amount, paid_amount, base_amount, status) "
                "VALUES ('O-ORD', 'O-ORD', 'NO-SUCH-CUST', %s, %s, 1, 100, 0, 100, 'Active');",
                (today, fx["base_curr"]),
            )
            checks["orphan_purchase"], _ = _expect_db_error(
                cur, "sp_o3",
                "INSERT INTO public.purchases (id, invoice_no, supplier_id, supplier_name, invoice_date, currency, exchange_rate, original_amount, amount_yer, grand_total_yer, warehouse_id) "
                "VALUES ('O-PUR', 'O-PUR', 'NO-SUCH-SUP', 'X', %s, %s, 1, 100, 100, 100, 'NO-SUCH-WH');",
                (today, fx["base_curr"]),
            )
            # Seed valid linked docs inside savepoint to test hard-delete blocks
            cur.execute("INSERT INTO public.customers (id, name, phone) VALUES ('HD-CUST', 'HD Cust', '770000111');")
            cur.execute(
                "INSERT INTO public.orders (id, order_no, customer_id, order_date, currency, exchange_rate, total_amount, paid_amount, base_amount, status) "
                "VALUES ('HD-ORD', 'HD-ORD', 'HD-CUST', %s, %s, 1, 100, 0, 100, 'Active');",
                (today, fx["base_curr"]),
            )
            cur.execute("INSERT INTO public.suppliers (id, name, phone) VALUES ('HD-SUP', 'HD Sup', '770000222');")
            cur.execute(
                "INSERT INTO public.purchases (id, invoice_no, supplier_id, supplier_name, invoice_date, currency, exchange_rate, original_amount, amount_yer, grand_total_yer, warehouse_id) "
                "VALUES ('HD-PUR', 'HD-PUR', 'HD-SUP', 'HD Sup', %s, %s, 1, 100, 100, 100, %s);",
                (today, fx["base_curr"], fx["warehouse_id"]),
            )
            cur.execute(
                "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, currency, exchange_rate, status) "
                "VALUES ('HD-JV', 'HD-JV', %s, 'HD Test', %s, %s, 50, 50, 50, 'Manual', %s, 1, 'Posted');",
                (today, fx["cash_acc"], fx["rev_acc"], fx["base_curr"]),
            )
            cur.execute(
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('HD-L1', 'HD-JV', %s, 50, 0, 50, 0), ('HD-L2', 'HD-JV', %s, 0, 50, 0, 50);",
                (fx["cash_acc"], fx["rev_acc"]),
            )
            checks["del_account_blocked"], _ = _expect_db_error(cur, "sp_d1", "DELETE FROM public.chart_of_accounts WHERE id = %s;", (fx["cash_acc"],))
            checks["del_customer_blocked"], _ = _expect_db_error(cur, "sp_d2", "DELETE FROM public.customers WHERE id = 'HD-CUST';")
            checks["del_supplier_blocked"], _ = _expect_db_error(cur, "sp_d3", "DELETE FROM public.suppliers WHERE id = 'HD-SUP';")
            checks["del_warehouse_blocked"], _ = _expect_db_error(cur, "sp_d4", "DELETE FROM public.warehouses WHERE id = %s;", (fx["warehouse_id"],))
            assert all(checks.values()), f"Constraint check failed: {checks}"
        finally:
            cur.execute("ROLLBACK TO SAVEPOINT sp_t2_master;")
            cur.connection.rollback()
    return f"all_7_blocked={all(checks.values())} ({list(checks.keys())})"


def run_t3_db_and_api_imbalance_break():
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    # 3A: Direct SQL bypass with 0.0001 imbalance (must fail at COMMIT via deferred trigger)
    sql_unbal_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, currency, exchange_rate, status) "
                "VALUES ('BRK-JV-1', 'BRK-JV-1', %s, 'SQL Imbalance Test', %s, %s, 1000, 1000, 1000, 'Manual', %s, 1, 'Posted');",
                (today, fx["cash_acc"], fx["rev_acc"], fx["base_curr"]),
            )
            cur.execute(
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('BRK-L1', 'BRK-JV-1', %s, 1000.0000, 0, 1000.0000, 0), ('BRK-L2', 'BRK-JV-1', %s, 0, 999.9999, 0, 999.9999);",
                (fx["cash_acc"], fx["rev_acc"]),
            )
    except psycopg2.Error:
        sql_unbal_blocked = True

    # 3B: Direct SQL zero-sum posted entry (must fail at COMMIT via tightened guard)
    sql_zero_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, currency, exchange_rate, status) "
                "VALUES ('BRK-JV-0', 'BRK-JV-0', %s, 'SQL Zero Test', %s, %s, 0, 0, 0, 'Manual', %s, 1, 'Posted');",
                (today, fx["cash_acc"], fx["rev_acc"], fx["base_curr"]),
            )
            cur.execute(
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('BRK-Z1', 'BRK-JV-0', %s, 0, 0, 0, 0), ('BRK-Z2', 'BRK-JV-0', %s, 0, 0, 0, 0);",
                (fx["cash_acc"], fx["rev_acc"]),
            )
    except psycopg2.Error:
        sql_zero_blocked = True

    # 3C: Tampered API payload on /api/journal (unbalanced lines)
    app.testing = True
    token = generate_auth_token({"id": fx["user"]["id"], "username": fx["user"]["username"], "role": fx["user"]["role"]})
    resp = app.test_client().post(
        "/api/journal",
        json={
            "date": today, "description": "Tampered Unbalanced API",
            "lines": [
                {"account_id": fx["cash_acc"], "debit": 500, "credit": 0},
                {"account_id": fx["rev_acc"], "debit": 0, "credit": 400},
            ],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    body = resp.get_json(silent=True) or {}
    api_blocked = (resp.status_code >= 400) or (body.get("success") is False)
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM public.journal_entries;")
        jv_cnt = int(cur.fetchone()["c"])
    assert sql_unbal_blocked and sql_zero_blocked and api_blocked and jv_cnt == 0, (
        f"T3 failed: sql_unbal={sql_unbal_blocked}, sql_zero={sql_zero_blocked}, api={api_blocked} ({resp.status_code}), jv_cnt={jv_cnt}"
    )
    return f"sql_0.0001_diff_blocked={sql_unbal_blocked}, sql_zero_blocked={sql_zero_blocked}, api_blocked={api_blocked} (HTTP {resp.status_code}), residual_jv={jv_cnt}"
