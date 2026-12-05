# tests/audit/test_inventory_transfers_and_adjustments.py
# Phase 4 Audit Suite: Warehouse Transfers, Stock Adjustments, GL 105.* Sync & IFRS Guards (I1..I2)

from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor, today_str
from services.pg.decimal_math import to_dec
from services.pg.pg_purchases import add_purchase
from services.pg.pg_warehouses import transfer_warehouse_stock, reverse_warehouse_transfer
from services.pg.pg_warehouses_write import add_warehouse, toggle_warehouse_status, delete_warehouse_if_empty
from services.pg.pg_inventory import add_or_update_inventory, delete_inventory
from services.pg.pg_inventory_adjust import adjust_inventory, reverse_inventory_adjustment
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.security.period_lock import toggle_fiscal_period
from tests.audit.audit_helpers import get_live_fixtures


def _get_two_warehouses(cur):
    cur.execute("SELECT id, name, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 2;")
    rows = [dict(r) for r in cur.fetchall()]
    assert len(rows) >= 2, "Need at least 2 active warehouses for transfer tests"
    return rows[0], rows[1]


def _acc_bal(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return to_dec(cur.fetchone()["current_balance"])


def _assert_inv_ws_gl_match(cur, inv_id, label):
    cur.execute("SELECT quantity, unit_cost FROM public.inventory WHERE id = %s;", (inv_id,))
    inv = cur.fetchone()
    inv_q, u_cost = to_dec(inv["quantity"]), to_dec(inv["unit_cost"])
    cur.execute("SELECT COALESCE(SUM(quantity), 0) AS s FROM public.warehouse_stock WHERE inventory_id = %s;", (inv_id,))
    ws_sum = to_dec(cur.fetchone()["s"])
    assert inv_q == ws_sum, f"[{label}] inventory.quantity ({inv_q}) != SUM(warehouse_stock) ({ws_sum})"
    cur.execute("""
        SELECT COALESCE(SUM(current_balance), 0) AS gl
        FROM public.chart_of_accounts
        WHERE account_code LIKE '105%%' AND id <> 'ACC-105-05' AND is_group = FALSE;
    """)
    gl_105 = to_dec(cur.fetchone()["gl"])
    cur.execute("SELECT COALESCE(SUM(ws.quantity * i.unit_cost), 0) AS val FROM public.warehouse_stock ws JOIN public.inventory i ON ws.inventory_id = i.id;")
    phys_val = to_dec(cur.fetchone()["val"])
    assert phys_val == gl_105, f"[{label}] Physical valuation ({phys_val}) != GL 105.* ({gl_105})"
    return inv_q, to_dec(inv_q * u_cost), phys_val


def run_i1_warehouse_transfers_gl_and_reversal():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        wh1, wh2 = _get_two_warehouses(cur)
        pre_wh1_gl = _acc_bal(cur, wh1["account_id"])
        pre_wh2_gl = _acc_bal(cur, wh2["account_id"])

    today = today_str()
    item_name = "حرير فرنسي فاخر - اختبار مناقلة I1"
    add_purchase({
        "supplier_name": "مورد أقمشة اختبار I1", "supplier_phone": "770000101",
        "warehouse_id": wh1["id"], "date": today, "pay_type": "آجل",
        "currency": fx["base_curr"], "created_by": fx["user_id"],
        "items": [{"item_name": item_name, "unit": "متر", "qty": 10, "cost": 1250.25}],
    })

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT id FROM public.inventory WHERE name = %s LIMIT 1;", (item_name,))
        inv_id = cur.fetchone()["id"]
        _assert_inv_ws_gl_match(cur, inv_id, "I1-PreTransfer")

    trf_qty = Decimal("3.3333")
    res = transfer_warehouse_stock({
        "inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": wh2["id"],
        "quantity": trf_qty, "transfer_date": today, "notes": "مناقلة اختبارية I1", "user_id": fx["user_id"],
    })
    trf_ref = res["transfer_ref"]
    exp_trf_val = to_dec(trf_qty * Decimal("1250.2500"))

    with get_db_cursor(commit=False) as cur:
        _assert_inv_ws_gl_match(cur, inv_id, "I1-PostTransfer")
        cur.execute("SELECT warehouse_id, quantity FROM public.warehouse_stock WHERE inventory_id = %s;", (inv_id,))
        ws = {r["warehouse_id"]: to_dec(r["quantity"]) for r in cur.fetchall()}
        assert ws[wh1["id"]] == Decimal("6.6667") and ws[wh2["id"]] == Decimal("3.3333"), f"ws mismatch: {ws}"
        assert _acc_bal(cur, wh2["account_id"]) == to_dec(pre_wh2_gl + exp_trf_val)
        assert _acc_bal(cur, wh1["account_id"]) == to_dec(pre_wh1_gl + Decimal("12502.5000") - exp_trf_val)

    for bad_payload, label in (
        ({"inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": wh1["id"], "quantity": 1}, "same-wh"),
        ({"inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": wh2["id"], "quantity": 999}, "over-qty"),
    ):
        try:
            transfer_warehouse_stock(bad_payload)
            raise AssertionError(f"Expected ValueError for {label}")
        except ValueError:
            pass

    period_key = today[:7]
    toggle_fiscal_period(period_key, True, user_id=fx["user_id"], notes="I1 lock test")
    try:
        try:
            transfer_warehouse_stock({"inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": wh2["id"], "quantity": 1, "transfer_date": today, "user_id": fx["user_id"]})
            raise AssertionError("Transfer in locked period was not blocked")
        except Exception as exc:
            assert any(w in str(exc).lower() for w in ("مغلق", "مقفل", "locked", "period"))
    finally:
        toggle_fiscal_period(period_key, False, user_id=fx["user_id"], notes="I1 unlock")

    rev = reverse_warehouse_transfer({"transfer_ref": trf_ref, "reason": "تصحيح مناقلة اختبارية", "reversal_date": today, "user_id": fx["user_id"]})
    assert rev["success"] and rev["reversal_entry_no"]
    try:
        reverse_warehouse_transfer({"transfer_ref": trf_ref, "reason": "عكس مكرر", "reversal_date": today, "user_id": fx["user_id"]})
        raise AssertionError("Double transfer reversal was not blocked")
    except ValueError:
        pass

    with get_db_cursor(commit=False) as cur:
        _assert_inv_ws_gl_match(cur, inv_id, "I1-PostReversal")
        assert _acc_bal(cur, wh2["account_id"]) == pre_wh2_gl
        assert _acc_bal(cur, wh1["account_id"]) == to_dec(pre_wh1_gl + Decimal("12502.5000"))

    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return f"trf={trf_ref}, val={exp_trf_val}, locked_blocked=True, reversed=True, radar=HEALTHY"


def run_i2_adjustments_immutability_and_stock_guards():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        wh1, _wh2 = _get_two_warehouses(cur)

    today = today_str()
    item_name = "دانتيل أبيض - اختبار جرد I2"
    add_purchase({
        "supplier_name": "مورد أقمشة اختبار I2", "supplier_phone": "770000102",
        "warehouse_id": wh1["id"], "date": today, "pay_type": "آجل",
        "currency": fx["base_curr"], "created_by": fx["user_id"],
        "items": [{"item_name": item_name, "unit": "متر", "qty": 20, "cost": 500}],
    })

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id FROM public.inventory WHERE name = %s LIMIT 1;", (item_name,))
        inv_id = cur.fetchone()["id"]
        cur.execute("UPDATE public.inventory SET reserved_qty = 5.0000 WHERE id = %s;", (inv_id,))
        cur.execute("UPDATE public.warehouse_stock SET reserved_qty = 5.0000 WHERE warehouse_id = %s AND inventory_id = %s;", (wh1["id"], inv_id))

    for bad_args, label in (
        ({"item_id": inv_id, "warehouse_id": wh1["id"], "adj_type": "wastage", "variance_qty": 16, "date": today}, "exceed-available"),
        ({"item_id": inv_id, "warehouse_id": wh1["id"], "adj_type": "typo_mode", "variance_qty": 1, "date": today}, "invalid-type"),
    ):
        try:
            adjust_inventory(bad_args)
            raise AssertionError(f"Expected ValueError for {label}")
        except ValueError:
            pass

    w_res = adjust_inventory({"item_id": inv_id, "warehouse_id": wh1["id"], "adj_type": "wastage", "variance_qty": Decimal("2.5000"), "date": today, "reason": "تالف قص اختباري", "user_id": fx["user_id"]})
    g_res = adjust_inventory({"item_id": inv_id, "warehouse_id": wh1["id"], "adj_type": "gain", "variance_qty": Decimal("1.2500"), "date": today, "reason": "فائض جردي اختباري", "user_id": fx["user_id"]})

    with get_db_cursor(commit=False) as cur:
        q_now, item_val_now, _ = _assert_inv_ws_gl_match(cur, inv_id, "I2-PostAdjustments")
        assert q_now == Decimal("18.7500") and item_val_now == Decimal("9375.0000")

    rev_w = reverse_inventory_adjustment({"tx_id": w_res["tx_id"], "reason": "تصحيح قيد تالف", "reversal_date": today, "user_id": fx["user_id"]})
    assert rev_w["success"] and rev_w["reversal_entry_no"]
    try:
        reverse_inventory_adjustment({"tx_id": w_res["tx_id"], "reason": "عكس مكرر", "reversal_date": today, "user_id": fx["user_id"]})
        raise AssertionError("Double adjustment reversal was not blocked")
    except ValueError:
        pass

    with get_db_cursor(commit=False) as cur:
        q_rev, item_val_rev, _ = _assert_inv_ws_gl_match(cur, inv_id, "I2-PostReversal")
        assert q_rev == Decimal("21.2500") and item_val_rev == Decimal("10625.0000")

    upd = add_or_update_inventory({"id": inv_id, "name": item_name, "quantity": Decimal("21.2500"), "reserved_qty": Decimal("5.0000"), "unit_cost": Decimal("500.0000"), "location": wh1["id"]})
    assert upd["success"]

    try:
        delete_inventory({"id": inv_id})
        raise AssertionError("App delete_inventory should block item with stock/movements")
    except ValueError:
        pass

    with get_db_cursor(commit=True) as cur:
        for idx, sql_stmt in enumerate((
            ("DELETE FROM public.inventory_transactions WHERE id = %s;", (w_res["tx_id"],)),
            ("UPDATE public.inventory_transactions SET quantity = -999 WHERE id = %s;", (w_res["tx_id"],)),
            ("DELETE FROM public.inventory WHERE id = %s;", (inv_id,)),
            ("DELETE FROM public.warehouses WHERE id = %s;", (wh1["id"],)),
            ("UPDATE public.warehouses SET account_id = NULL WHERE id = %s;", (wh1["id"],)),
        ), 1):
            cur.execute(f"SAVEPOINT sp_i2_{idx};")
            try:
                cur.execute(sql_stmt[0], sql_stmt[1])
                raise AssertionError(f"Migration 012 SQL guard #{idx} did not block mutation")
            except psycopg2.Error:
                cur.execute(f"ROLLBACK TO SAVEPOINT sp_i2_{idx};")

    tmp_wh = add_warehouse({"code": "TMP-I2", "name": "مستودع اختبار مؤقت I2", "location": "اختبار", "user_id": fx["user_id"]})["data"]["id"]
    try:
        toggle_warehouse_status({"id": tmp_wh})
        try:
            transfer_warehouse_stock({"inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": tmp_wh, "quantity": 1, "transfer_date": today, "user_id": fx["user_id"]})
            raise AssertionError("Transfer into inactive warehouse was not blocked")
        except ValueError:
            pass
        with get_db_cursor(commit=True) as cur:
            cur.execute("SAVEPOINT sp_inactive_ws;")
            try:
                cur.execute("INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty) VALUES (%s, %s, %s, 1.0000, 0.0000);", (f"WS-TEST-{tmp_wh}", tmp_wh, inv_id))
                raise AssertionError("DB trigger did not block inbound stock into inactive warehouse")
            except psycopg2.Error:
                cur.execute("ROLLBACK TO SAVEPOINT sp_inactive_ws;")
    finally:
        delete_warehouse_if_empty({"id": tmp_wh})

    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return f"wastage={w_res['tx_id']}, gain={g_res['tx_id']}, guards=6/6_BLOCKED, radar=HEALTHY"
