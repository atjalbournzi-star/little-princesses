# tests/audit/test_products_and_pos.py
# S1: Ready Products Multi-Variant Valuation, POS Split Payment, Over-Sell Block & Cross-Warehouse Size Exchange
# S2: POS/Order Immutability (App+SQL), Product Archive Protection, Full POS Return & Post-Return Guards

import datetime
from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_orders_write import add_order
from services.pg.pg_pos_exchange import exchange_pos_size_atomic
from services.pg.pg_pos_return import return_pos_order_atomic
from services.pg.pg_products import add_product
from services.pg.pg_products_delete import delete_product
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures, existing_operational_tables


def _clean_ops():
    with get_db_cursor(commit=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")


def run_s1_ready_products_pos_and_exchange():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        cur.execute("SELECT id, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 2;")
        whs = [dict(r) for r in cur.fetchall()]
    wh_a = whs[0]["id"]
    wh_b = whs[1]["id"] if len(whs) > 1 else wh_a

    # 1. Create two ready products in two warehouses (to test cross-warehouse exchange too)
    p1 = create_ready_product_with_variants({
        "name": "فستان أميرة السهرة الجاهز", "warehouse_id": wh_a, "entry_date": today, "user_id": fx["user_id"],
        "variants": [
            {"age_size": "4-6Y", "color_name": "وردي", "cost_price": 4000, "selling_price": 9000, "stock_qty": 2},
            {"age_size": "6-8Y", "color_name": "أبيض", "cost_price": 4500, "selling_price": 10000, "stock_qty": 2},
        ],
    })
    p2 = create_ready_product_with_variants({
        "name": "فستان التاج الملكي الجاهز", "warehouse_id": wh_b, "entry_date": today, "user_id": fx["user_id"],
        "variants": [
            {"age_size": "8-10Y", "color_name": "ذهبي", "cost_price": 5200, "selling_price": 12000, "stock_qty": 3},
        ],
    })
    v_small = p1["variants"][0]
    v_cross = p2["variants"][0]

    # 2. Negative: Block overselling beyond available variant stock (3 > 2)
    oversell_blocked = False
    try:
        add_order({
            "is_pos": True, "order_date": today, "user_id": fx["user_id"],
            "items": [{"variant_id": v_small["id"], "quantity": 3, "unit_price": 9000}],
        })
    except ValueError:
        oversell_blocked = True
    assert oversell_blocked, "POS oversell beyond stock_qty was not blocked!"

    # 3. Valid POS Sale with Split Payment (Cash 5,000 + Bank 4,000 = 9,000, COGS = 4,000)
    sale = add_order({
        "is_pos": True, "order_date": today, "user_id": fx["user_id"],
        "split_payment_details": {"cash_amount": 5000, "bank_amount": 4000, "bank_account_id": fx["bank_acc"]},
        "items": [{"variant_id": v_small["id"], "quantity": 1, "unit_price": 9000}],
    })
    assert Decimal(str(sale["cogs_amount"])) == Decimal("4000.0000")

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["cash_acc"],))
        cash_b = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["bank_acc"],))
        bank_b = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["rev_acc"],))
        rev_b = Decimal(str(cur.fetchone()["current_balance"]))
    assert cash_b == Decimal("5000.0000") and bank_b == Decimal("4000.0000") and rev_b == Decimal("9000.0000")

    # 4. Cross-Warehouse Size Exchange (4-6Y @ 9000/4000 -> 8-10Y @ 12000/5200): price_diff=+3000, cogs_diff=+1200
    ex = exchange_pos_size_atomic({
        "order_id": sale["id"], "old_variant_id": v_small["id"], "new_variant_id": v_cross["id"],
        "quantity": 1, "payment_method": "نقد (كاش)", "exchange_date": today, "user_id": fx["user_id"],
    })
    assert Decimal(str(ex["price_diff"])) == Decimal("3000.0000") and Decimal(str(ex["cogs_diff"])) == Decimal("1200.0000")

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT stock_qty FROM public.product_variants WHERE id = %s;", (v_small["id"],))
        q_old = Decimal(str(cur.fetchone()["stock_qty"]))
        cur.execute("SELECT stock_qty FROM public.product_variants WHERE id = %s;", (v_cross["id"],))
        q_new = Decimal(str(cur.fetchone()["stock_qty"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["rev_acc"],))
        rev_after = Decimal(str(cur.fetchone()["current_balance"]))
    radar = check_accounting_integrity()
    assert q_old == Decimal("2.0000") and q_new == Decimal("2.0000") and rev_after == Decimal("12000.0000")
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"]), f"Radar unhealthy: {radar}"
    return f"oversell_blocked=True, split_pos(5k+4k)=9k, cross_wh_exchange(price+3k,cogs+1.2k)=OK, radar=HEALTHY"


def run_s2_pos_immutability_return_and_product_archive():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    # 1. Product Archive Protection (must NEVER delete production_orders)
    prod = add_product({"model_name": "موديل اختبار الأرشفة", "base_price": 15000, "cost_price": 6000})
    prod_id = prod["id"]
    with get_db_cursor(commit=True) as cur:
        cur.execute("INSERT INTO public.customers (id, name, phone) VALUES ('ARCH-C1', 'عميلة أرشفة', '774440001') ON CONFLICT (id) DO NOTHING;")
        cur.execute(
            "INSERT INTO public.orders (id, order_no, customer_id, product_id, order_date, currency, exchange_rate, subtotal, total_amount, paid_amount, base_amount, status) "
            "VALUES ('ARCH-O1', 'ARCH-O1', 'ARCH-C1', %s, %s, %s, 1.0, 15000, 15000, 0, 15000, 'Active');",
            (prod_id, today, fx["base_curr"]),
        )
        cur.execute(
            "INSERT INTO public.production_orders (id, production_order_no, order_id, product_id, status, stage) "
            "VALUES ('ARCH-PO1', 'ARCH-PO1', 'ARCH-O1', %s, 'In Progress', 'القص والتحضير');",
            (prod_id,),
        )
    del_res = delete_product({"id": prod_id})
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT status FROM public.products WHERE id = %s;", (prod_id,))
        p_st = (cur.fetchone() or {}).get("status")
        cur.execute("SELECT COUNT(*) AS c FROM public.production_orders WHERE id = 'ARCH-PO1';")
        po_cnt = int(cur.fetchone()["c"])
    assert del_res.get("archived") is True and p_st == "Inactive" and po_cnt == 1, "Product delete failed archive guard!"

    # 2. Create ready product & POS sale, then verify IFRS Immutability (App overwrite + Direct SQL UPDATE/DELETE)
    rp = create_ready_product_with_variants({
        "name": "فستان مرتجع اختباري", "warehouse_id": fx["warehouse_id"], "entry_date": today, "user_id": fx["user_id"],
        "variants": [
            {"age_size": "2-4Y", "color_name": "أزرق", "cost_price": 3000, "selling_price": 7500, "stock_qty": 2},
            {"age_size": "4-6Y", "color_name": "أزرق", "cost_price": 3000, "selling_price": 7500, "stock_qty": 2},
        ],
    })
    v1, v2 = rp["variants"][0], rp["variants"][1]
    sale = add_order({
        "is_pos": True, "order_date": today, "user_id": fx["user_id"], "payment_method": "نقد (كاش)",
        "items": [{"variant_id": v1["id"], "quantity": 1, "unit_price": 7500}],
    })
    sale_id = sale["id"]

    app_overwrite_blocked = False
    try:
        add_order({"id": sale_id, "order_no": sale["order_no"], "is_pos": True, "order_date": today, "items": [{"variant_id": v1["id"], "quantity": 1, "unit_price": 100}]})
    except ValueError:
        app_overwrite_blocked = True

    sql_upd_blocked = sql_del_blocked = sql_item_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.orders SET total_amount = 1 WHERE id = %s;", (sale_id,))
    except psycopg2.Error:
        sql_upd_blocked = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.orders WHERE id = %s;", (sale_id,))
    except psycopg2.Error:
        sql_del_blocked = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.order_items WHERE order_id = %s;", (sale_id,))
    except psycopg2.Error:
        sql_item_blocked = True

    assert app_overwrite_blocked and sql_upd_blocked and sql_del_blocked and sql_item_blocked, (
        f"POS immutability failed: app={app_overwrite_blocked}, upd={sql_upd_blocked}, del={sql_del_blocked}, item={sql_item_blocked}"
    )

    # 3. Full POS Return -> restores stock to 2, zeros Revenue & Cash & COGS, blocks double-return & post-return exchange
    ret = return_pos_order_atomic(sale_id, {"reason": "اختبار مرتجع POS", "return_date": today, "user_id": fx["user_id"]})
    assert ret["success"] is True and Decimal(str(ret["cogs_reversed"])) == Decimal("3000.0000")

    dup_ret_blocked = ex_after_ret_blocked = False
    try:
        return_pos_order_atomic(sale_id, {"reason": "تكرار مرتجع", "return_date": today, "user_id": fx["user_id"]})
    except ValueError:
        dup_ret_blocked = True
    try:
        exchange_pos_size_atomic({"order_id": sale_id, "old_variant_id": v1["id"], "new_variant_id": v2["id"], "quantity": 1})
    except ValueError:
        ex_after_ret_blocked = True

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT stock_qty FROM public.product_variants WHERE id = %s;", (v1["id"],))
        q_restored = Decimal(str(cur.fetchone()["stock_qty"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["rev_acc"],))
        rev_zero = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["cash_acc"],))
        cash_zero = Decimal(str(cur.fetchone()["current_balance"]))
    radar = check_accounting_integrity()
    assert dup_ret_blocked and ex_after_ret_blocked and q_restored == Decimal("2.0000") and rev_zero == cash_zero == Decimal("0.0000")
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "product_archived=True, pos_lock(app+sql+items)=True, full_return_restored(rev=cash=0,qty=2), dup_ret_and_ex_blocked=True, radar=HEALTHY"
