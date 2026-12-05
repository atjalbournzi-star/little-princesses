# tests/audit/test_inventory_costing_and_backdate.py
# Phase 4 CPA Costing Engine Audit (I3): Moving Weighted Average, Partial Return, Wastage, Backdate Block & Transfer

from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor, today_str
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_purchases import add_purchase
from services.pg.pg_pos import process_pos_sale_atomic
from services.pg.pg_pos_partial_return import return_pos_items_partial
from services.pg.pg_inventory_adjust import adjust_inventory
from services.pg.pg_warehouses import transfer_warehouse_stock
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures


def _gl_105_total(cur):
    cur.execute("""
        SELECT COALESCE(SUM(current_balance), 0) AS s
        FROM public.chart_of_accounts
        WHERE account_code LIKE '105%%' AND id <> 'ACC-105-05' AND is_group = FALSE;
    """)
    return to_dec(cur.fetchone()["s"])


def _acc_bal(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return to_dec(cur.fetchone()["current_balance"])


def _item_state(cur, inv_id):
    cur.execute("SELECT quantity, unit_cost FROM public.inventory WHERE id = %s;", (inv_id,))
    r = cur.fetchone()
    q, c = to_dec(r["quantity"]), to_dec(r["unit_cost"])
    cur.execute("SELECT COALESCE(SUM(quantity), 0) AS s FROM public.warehouse_stock WHERE inventory_id = %s;", (inv_id,))
    ws_q = to_dec(cur.fetchone()["s"])
    assert q == ws_q, f"inventory.quantity ({q}) != SUM(warehouse_stock) ({ws_q})"
    return q, c, to_dec(q * c)


def run_i3_weighted_avg_costing_and_backdate_guard():
    ym = today_str()[:7]
    d1, d2, d3, d4, d5 = f"{ym}-01", f"{ym}-02", f"{ym}-03", f"{ym}-04", f"{ym}-05"

    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        cur.execute("SELECT id, name, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 2;")
        whs = [dict(r) for r in cur.fetchall()]
        assert len(whs) >= 2, "Need at least 2 active warehouses"
        wh1, wh2 = whs[0], whs[1]
        base_gl_105 = _gl_105_total(cur)
        base_wh1_gl = _acc_bal(cur, wh1["account_id"])
        base_wh2_gl = _acc_bal(cur, wh2["account_id"])

    item_name = "قماش كشمير - اختبار التكلفة المرجحة I3"

    # Day 1: Purchase 10 units @ 100 = 1,000
    add_purchase({
        "supplier_name": "مورد اختبار التكلفة I3", "supplier_phone": "770000103",
        "warehouse_id": wh1["id"], "date": d1, "pay_type": "آجل",
        "currency": fx["base_curr"], "created_by": fx["user_id"],
        "items": [{"item_name": item_name, "unit": "قطعة", "qty": 10, "cost": 100}],
    })
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT id FROM public.inventory WHERE name = %s LIMIT 1;", (item_name,))
        inv_id = cur.fetchone()["id"]
        q1, c1, v1 = _item_state(cur, inv_id)
        assert (q1, c1, v1) == (Decimal("10.0000"), Decimal("100.0000"), Decimal("1000.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("1000.0000")

    # Day 2: Purchase 10 units @ 120 = 1,200 -> Moving WA = 2,200 / 20 = 110.0000
    add_purchase({
        "supplier_name": "مورد اختبار التكلفة I3", "supplier_phone": "770000103",
        "warehouse_id": wh1["id"], "date": d2, "pay_type": "آجل",
        "currency": fx["base_curr"], "created_by": fx["user_id"],
        "items": [{"item_name": item_name, "unit": "قطعة", "qty": 10, "cost": 120}],
    })
    with get_db_cursor(commit=False) as cur:
        q2, c2, v2 = _item_state(cur, inv_id)
        assert (q2, c2, v2) == (Decimal("20.0000"), Decimal("110.0000"), Decimal("2200.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("2200.0000")

    # Day 3: Sell 15 units -> COGS = 15 * 110 = 1,650.0000 | Remaining = 5 * 110 = 550.0000
    with get_db_cursor(commit=True) as cur:
        sale_res = process_pos_sale_atomic(cur, {
            "order_date": d3, "warehouse_id": wh1["id"], "payment_method": "نقد (كاش)",
            "currency": fx["base_curr"],
            "items": [{"inventory_id": inv_id, "product_name": item_name, "quantity": 15, "unit_price": 200}],
        }, resolved_user=fx["user_id"])
    assert to_dec(sale_res["cogs_amount"]) == Decimal("1650.0000"), f"Expected COGS 1650, got {sale_res['cogs_amount']}"
    with get_db_cursor(commit=False) as cur:
        q3, c3, v3 = _item_state(cur, inv_id)
        assert (q3, c3, v3) == (Decimal("5.0000"), Decimal("110.0000"), Decimal("550.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("550.0000")

    # Day 4: Partial Sales Return of 5 units -> COGS reversed = 550.0000 | Remaining = 10 * 110 = 1,100.0000
    ret_res = return_pos_items_partial(sale_res["id"], {
        "return_date": d4, "reason": "مرتجع جزئي 5 وحدات - اختبار I3", "user_id": fx["user_id"],
        "items": [{"inventory_id": inv_id, "quantity": 5}],
    })
    assert to_dec(ret_res["cogs_reversed"]) == Decimal("550.0000")
    assert to_dec(ret_res["refund_amount"]) == Decimal("1000.0000")
    try:
        return_pos_items_partial(sale_res["id"], {"return_date": d4, "reason": "مرتجع زائد", "items": [{"inventory_id": inv_id, "quantity": 11}]})
        raise AssertionError("Over-return (> remaining sold qty) was not blocked")
    except ValueError:
        pass
    with get_db_cursor(commit=False) as cur:
        q4, c4, v4 = _item_state(cur, inv_id)
        assert (q4, c4, v4) == (Decimal("10.0000"), Decimal("110.0000"), Decimal("1100.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("1100.0000")

    # Day 5: Stock Adjustment (Wastage) of 2 units -> Cost = 220.0000 | Remaining = 8 * 110 = 880.0000
    adj_res = adjust_inventory({
        "item_id": inv_id, "warehouse_id": wh1["id"], "adj_type": "wastage",
        "variance_qty": 2, "date": d5, "reason": "عجز جردي 2 وحدة - اختبار I3", "user_id": fx["user_id"],
    })
    assert to_dec(adj_res["adj_amount"]) == Decimal("220.0000")
    with get_db_cursor(commit=False) as cur:
        q5, c5, v5 = _item_state(cur, inv_id)
        assert (q5, c5, v5) == (Decimal("8.0000"), Decimal("110.0000"), Decimal("880.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("880.0000")

    # Killer Case: Backdated Purchase (Day 2 < Day 3 posted sale) MUST be blocked atomically!
    backdate_blocked = False
    try:
        add_purchase({
            "supplier_name": "مورد اختبار الأثر الرجعي I3", "supplier_phone": "770000104",
            "warehouse_id": wh1["id"], "date": d2, "pay_type": "آجل",
            "currency": fx["base_curr"], "created_by": fx["user_id"],
            "items": [{"item_name": item_name, "unit": "قطعة", "qty": 10, "cost": 200}],
        })
    except (psycopg2.Error, ValueError) as exc:
        assert "Backdate" in str(exc) or "تاريخ سابق" in str(exc)
        backdate_blocked = True
    assert backdate_blocked, "Backdated purchase before posted sale was NOT blocked!"

    with get_db_cursor(commit=False) as cur:
        q_bd, c_bd, v_bd = _item_state(cur, inv_id)
        assert (q_bd, c_bd, v_bd) == (Decimal("8.0000"), Decimal("110.0000"), Decimal("880.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("880.0000")

    # Stock Transfer Check: Move 3 units from wh1 -> wh2 without inflating total GL 105.* (remains 880.0000)
    transfer_warehouse_stock({
        "inventory_id": inv_id, "from_warehouse_id": wh1["id"], "to_warehouse_id": wh2["id"],
        "quantity": 3, "transfer_date": d5, "notes": "مناقلة اختبار عدم التضخيم I3", "user_id": fx["user_id"],
    })
    with get_db_cursor(commit=False) as cur:
        q_tr, c_tr, v_tr = _item_state(cur, inv_id)
        assert (q_tr, c_tr, v_tr) == (Decimal("8.0000"), Decimal("110.0000"), Decimal("880.0000"))
        assert to_dec(_gl_105_total(cur) - base_gl_105) == Decimal("880.0000")
        assert to_dec(_acc_bal(cur, wh1["account_id"]) - base_wh1_gl) == Decimal("550.0000")
        assert to_dec(_acc_bal(cur, wh2["account_id"]) - base_wh2_gl) == Decimal("330.0000")

    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "WA=110.0000, cogs15=1650, ret5=550, wast2=220, rem8=880=GL105, backdate_blocked=True, transfer_no_inflation=True"
