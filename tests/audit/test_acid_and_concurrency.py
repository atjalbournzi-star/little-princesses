# tests/audit/test_acid_and_concurrency.py
# T4: Mid-Posting Failure Full ACID Rollback (Invoice saved -> Journal crashes)
# T5: True Concurrent Double-Post Race & Stock Race (Multi-Connection + Barrier)

import datetime
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch
import psycopg2
from app import app
from services.pg.db_pool import get_db_cursor
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_orders_write import add_order
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import get_live_fixtures


def run_t4_mid_posting_failure_rollback():
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    crashed = False
    with patch("services.pg.pg_purchases_write.post_purchase_journal", side_effect=RuntimeError("Simulated mid-posting crash")):
        try:
            add_purchase({
                "supplier_name": "Acid Rollback Sup", "supplier_phone": "778880004",
                "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
                "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
                "items": [{"item_name": "Acid Silk Roll", "unit": "متر", "qty": 5, "cost": 1000}],
            })
        except RuntimeError:
            crashed = True

    assert crashed, "Expected simulated RuntimeError was not raised!"
    with get_db_cursor(commit=False) as cur:
        residuals = {}
        for tbl in ("purchases", "purchase_items", "suppliers", "inventory", "warehouse_stock", "stock_movements", "journal_entries"):
            cur.execute(f"SELECT COUNT(*) AS c FROM public.{tbl};")
            residuals[tbl] = int(cur.fetchone()["c"])
    assert all(v == 0 for v in residuals.values()), f"Partial data persisted after crash: {residuals}"
    return f"crashed_after_header_and_stock={crashed}, full_rollback_residuals={residuals}"


def run_t5_concurrent_double_post_race():
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    # 5A: Simultaneous HTTP POST /api/purchases with identical Idempotency-Key
    app.testing = True
    token = generate_auth_token({"id": fx["user"]["id"], "username": fx["user"]["username"], "role": fx["user"]["role"]})
    idem_key = f"AUDIT-PUR-RACE-{uuid.uuid4().hex[:10]}"
    pur_payload = {
        "supplier_name": "Race Sup API", "supplier_phone": "778880005",
        "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
        "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
        "items": [{"item_name": "Race Silk API", "unit": "متر", "qty": 10, "cost": 250}],
    }
    b_api = threading.Barrier(2)

    def _fire_purchase(_):
        b_api.wait(timeout=10)
        c = app.test_client()
        r = c.post("/api/purchases", json=pur_payload, headers={"Authorization": f"Bearer {token}", "Idempotency-Key": idem_key})
        return r.status_code

    with ThreadPoolExecutor(max_workers=2) as ex:
        api_codes = list(ex.map(_fire_purchase, [1, 2]))

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM public.purchases;")
        pur_cnt = int(cur.fetchone()["c"])
        cur.execute("SELECT COUNT(*) AS c FROM public.journal_entries WHERE ref_type = 'Purchase' AND status = 'Posted';")
        pur_jv_cnt = int(cur.fetchone()["c"])
        cur.execute("SELECT COALESCE(SUM(quantity), 0) AS q FROM public.inventory WHERE name = 'Race Silk API';")
        inv_qty = Decimal(str(cur.fetchone()["q"]))
    assert pur_cnt == 1 and pur_jv_cnt == 1 and inv_qty == Decimal("10.0000"), (
        f"T5A failed: codes={api_codes}, pur={pur_cnt}, jv={pur_jv_cnt}, qty={inv_qty}"
    )

    # 5B: Simultaneous direct DB posting of same (ref_type='Purchase', ref_id='RACE-DOC-1') -> uq_journal_entries_active_doc_ref
    b_db = threading.Barrier(2)

    def _fire_db_jv(idx):
        b_db.wait(timeout=10)
        try:
            with get_db_cursor(commit=True) as cur:
                jid = f"RACE-JV-{idx}-{uuid.uuid4().hex[:6]}"
                cur.execute(
                    "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status) "
                    "VALUES (%s, %s, %s, 'DB Race', %s, %s, 100, 100, 100, 'Purchase', 'RACE-DOC-1', %s, 1, 'Posted');",
                    (jid, jid, today, fx["warehouse_acc"], fx["ap_acc"], fx["base_curr"]),
                )
                cur.execute(
                    "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                    "VALUES (%s, %s, %s, 100, 0, 100, 0), (%s, %s, %s, 0, 100, 0, 100);",
                    (f"{jid}-1", jid, fx["warehouse_acc"], f"{jid}-2", jid, fx["ap_acc"]),
                )
            return "ok"
        except psycopg2.Error as exc:
            return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as ex:
        db_race = list(ex.map(_fire_db_jv, [1, 2]))
    assert db_race.count("ok") == 1 and db_race.count("UniqueViolation") == 1, f"T5B failed: {db_race}"

    # 5C: Simultaneous POS sale for last 1 unit in stock (no negative stock / double deduction)
    inv_id, var_id = "AUDIT-INV-RACE", "AUDIT-VAR-RACE"
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO public.inventory (id, item_code, name, type, unit, quantity, reserved_qty, unit_cost, currency, location, status) "
            "VALUES (%s, %s, 'فستان سباق مخزون', 'Ready', 'قطعة', 1.0, 0.0, 4000.0, %s, %s, 'Available');",
            (inv_id, inv_id, fx["base_curr"], fx["warehouse_id"]),
        )
        cur.execute(
            "INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty) "
            "VALUES (%s, %s, %s, 1.0, 0.0);",
            (f"WS-{inv_id}-{fx['warehouse_id']}", fx["warehouse_id"], inv_id),
        )
        cur.execute(
            "INSERT INTO public.product_variants (id, inventory_id, warehouse_id, age_size, color_name, sku, barcode, stock_qty, cost_price, selling_price, is_active) "
            "VALUES (%s, %s, %s, '4-6Y', 'ذهبي', 'AUD-SKU-1', 'AUD-BC-1', 1.0, 4000.0, 9000.0, TRUE);",
            (var_id, inv_id, fx["warehouse_id"]),
        )

    b_pos = threading.Barrier(2)

    def _fire_pos(_):
        b_pos.wait(timeout=10)
        try:
            add_order({
                "is_pos": True, "order_type": "pos", "warehouse_id": fx["warehouse_id"],
                "customer_id": "CUST-GENERAL", "payment_method": "نقد (كاش)",
                "items": [{"inventory_id": inv_id, "variant_id": var_id, "product_name": "فستان سباق مخزون", "quantity": 1, "unit_price": 9000}],
            })
            return "ok"
        except Exception as exc:
            return f"err:{str(exc)[:40]}"

    with ThreadPoolExecutor(max_workers=2) as ex:
        pos_race = list(ex.map(_fire_pos, [1, 2]))
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT quantity FROM public.inventory WHERE id = %s;", (inv_id,))
        rem_stock = Decimal(str(cur.fetchone()["quantity"]))
    assert pos_race.count("ok") == 1 and rem_stock == Decimal("0.0000"), f"T5C failed: {pos_race}, rem={rem_stock}"

    return f"api_idem={api_codes}(pur={pur_cnt},jv={pur_jv_cnt},qty={inv_qty}), db_uq_race={db_race}, pos_stock_race={pos_race}(rem={rem_stock})"
