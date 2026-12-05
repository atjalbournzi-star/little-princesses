# tests/audit/test_orders_and_manufacturing.py
# M1: Deposit (ACC-202) -> Fabric WIP -> Piece-Rate Labor WIP (ACC-203 -> 105.05) -> Cash Delivery + Reversal -> Credit (0-Cash) Delivery + Reversal
# M2: Over-Collection Block at Delivery, Cancel-Order WIP Block, SQL Production-Order Delete Guard, and Tailor Piece-Rate Liquidation

import datetime
from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_orders_write import add_order
from services.pg.pg_factory_fabric import deduct_fabric
from services.pg.pg_factory_commission_approve import approve_tailor_commission_and_qc
from services.pg.pg_factory_delivery import deliver_and_settle_order, reverse_order_delivery
from services.pg.pg_orders_cancel import cancel_order
from services.pg.pg_piece_rates import liquidate_worker_pieces_atomic
from services.pg.pg_delivery_cogs import refresh_chart_balances_atomic
from services.pg.pg_wip_accounting import resolve_wip_account, resolve_cogs_account
from services.pg.account_resolver import resolve_customer_advance_account, resolve_labor_liability_account
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures, existing_operational_tables


def _clean_ops():
    with get_db_cursor(commit=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")


def _bal(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return Decimal(str(cur.fetchone()["current_balance"]))


def _seed_fabric_and_customer(fx, today, cust_id, cust_name, fab_name, qty, cost):
    add_purchase({
        "supplier_name": "مورد أقمشة المعمل", "supplier_phone": "775550001",
        "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
        "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
        "items": [{"item_name": fab_name, "unit": "متر", "qty": qty, "cost": cost}],
    })
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO public.customers (id, name, phone, status) VALUES (%s, %s, '775550002', 'Active') ON CONFLICT (id) DO NOTHING;",
            (cust_id, cust_name),
        )
        cur.execute("SELECT id FROM public.inventory WHERE name = %s LIMIT 1;", (fab_name,))
        fab_id = cur.fetchone()["id"]
    return fab_id


def run_m1_order_wip_delivery_and_reversals():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        adv_acc = resolve_customer_advance_account(cur)
        wip_acc = resolve_wip_account(cur)
        cogs_acc = resolve_cogs_account(cur)
        labor_acc = resolve_labor_liability_account(cur)

    fab_id = _seed_fabric_and_customer(fx, today, "MFG-C1", "أميرة التفصيل", "تفته تركي ملكي", 20, 500)

    # 1. Custom BTO order: total=25,000, cash deposit=10,000 -> ACC-202=10,000, Cash=10,000
    ord_res = add_order({
        "customer_id": "MFG-C1", "customer_name": "أميرة التفصيل", "child_name": "لمار",
        "order_date": today, "currency": fx["base_curr"], "payment_method": "نقد (كاش)",
        "account_id": fx["cash_acc"], "total_amount": 25000, "paid_amount": 10000,
        "item_mode": "CUSTOM_BESPOKE", "custom_design_title": "فستان أميرة ملكي مخصص",
        "user_id": fx["user_id"],
    })
    ord_id, ord_no = ord_res["id"], ord_res["order_no"]

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, production_order_no FROM public.production_orders WHERE order_id = %s LIMIT 1;", (ord_id,))
        po = cur.fetchone()
        assert po, "Production order was not auto-created for BTO order!"
        po_id = po["id"]
        assert _bal(cur, adv_acc) == Decimal("10000.0000") and _bal(cur, fx["cash_acc"]) == Decimal("10000.0000")

        # 2. Issue 4m fabric @ 500 = 2,000 to WIP (105.05)
        deduct_fabric(cur, fab_id, "تفته تركي ملكي", 4, "متر", po_id, "أميرة التفصيل", "لمار", warehouse_id=fx["warehouse_id"], created_by=fx["user_id"])
        # Assign decimal wages to cutter (1,200.50) & tailor (2,300.25) = 3,500.75 and advance stage to QC
        cur.execute("""
            UPDATE public.production_orders
            SET cutter_name = 'أبو علي القصاص', cutter_wage = 1200.50,
                tailor_name = 'المعلم سليم', tailor_wage = 2300.25,
                stage = 'الفحص والتشطيب النهائي '
            WHERE id = %s;
        """, (po_id,))
        refresh_chart_balances_atomic(cur)
        assert _bal(cur, wip_acc) == Decimal("2000.0000")

    # 3. QC approval -> auto-accrues labor 3,500.75 (Dr 105.05 WIP / Cr ACC-203) -> total WIP = 5,500.75
    qc = approve_tailor_commission_and_qc({"production_order_id": po_id, "order_no": ord_no, "quality_score": 5.0, "advance_stage": True})
    assert qc.get("success") is True
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, wip_acc) == Decimal("5500.7500") and _bal(cur, labor_acc) == Decimal("3500.7500")

    # 4. Cash Delivery (collect remaining 15,000) -> Revenue=25,000, Adv=0, Cash=25,000, WIP=0, COGS=5,500.75
    deliv_cash = deliver_and_settle_order({
        "order_id": ord_id, "amount_collected": 15000, "payment_method": "نقد (كاش)", "account_id": fx["cash_acc"],
    })
    assert deliv_cash.get("success") is True, f"Cash delivery failed: {deliv_cash}"
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, fx["rev_acc"]) == Decimal("25000.0000") and _bal(cur, adv_acc) == Decimal("0.0000")
        assert _bal(cur, fx["cash_acc"]) == Decimal("25000.0000") and _bal(cur, wip_acc) == Decimal("0.0000")
        assert _bal(cur, cogs_acc) == Decimal("5500.7500")
    radar1 = check_accounting_integrity()
    assert radar1["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar1["equations"]), f"Radar1: {radar1}"

    # 5. Reverse Cash Delivery -> restores Adv=10,000, Cash=10,000, WIP=5,500.75, Rev=0, COGS=0
    rev1 = reverse_order_delivery({"order_id": ord_id})
    assert rev1.get("success") is True and rev1.get("reversed_sales") and rev1.get("reversed_cogs")
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, fx["rev_acc"]) == Decimal("0.0000") and _bal(cur, adv_acc) == Decimal("10000.0000")
        assert _bal(cur, fx["cash_acc"]) == Decimal("10000.0000") and _bal(cur, wip_acc) == Decimal("5500.7500")
        assert _bal(cur, cogs_acc) == Decimal("0.0000")

    # 6. Credit Delivery with ZERO cash (amount_collected=0) -> AR=15,000, Adv=0, Rev=25,000, WIP=0, COGS=5,500.75
    deliv_credit = deliver_and_settle_order({"order_id": ord_id, "amount_collected": 0, "payment_method": "آجل"})
    assert deliv_credit.get("success") is True, f"Zero-cash delivery failed: {deliv_credit}"
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, fx["ar_acc"]) == Decimal("15000.0000") and _bal(cur, fx["rev_acc"]) == Decimal("25000.0000")
        assert _bal(cur, adv_acc) == Decimal("0.0000") and _bal(cur, wip_acc) == Decimal("0.0000")
        assert _bal(cur, cogs_acc) == Decimal("5500.7500")

    # 7. Reverse Zero-Cash Credit Delivery -> MUST still reverse SalesDelivery & ProductionCOGS!
    rev2 = reverse_order_delivery({"order_id": ord_id})
    assert rev2.get("success") is True and rev2.get("reversed_sales") and rev2.get("reversed_cogs")
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, fx["ar_acc"]) == Decimal("0.0000") and _bal(cur, fx["rev_acc"]) == Decimal("0.0000")
        assert _bal(cur, adv_acc) == Decimal("10000.0000") and _bal(cur, wip_acc) == Decimal("5500.7500")
        assert _bal(cur, cogs_acc) == Decimal("0.0000")
    radar2 = check_accounting_integrity()
    assert radar2["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar2["equations"]), f"Radar2: {radar2}"
    return "deposit(10k)->wip(mat2k+lab3500.75)->cash_deliv+rev->zero_cash_deliv+rev=OK, radar=HEALTHY"


def run_m2_mfg_guards_and_tailor_liquidation():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        wip_acc = resolve_wip_account(cur)
        cogs_acc = resolve_cogs_account(cur)
        labor_acc = resolve_labor_liability_account(cur)

    fab_id = _seed_fabric_and_customer(fx, today, "MFG-C2", "أميرة الحراسة", "دانتل فرنسي فاخر", 10, 500)
    ord_res = add_order({
        "customer_id": "MFG-C2", "customer_name": "أميرة الحراسة", "child_name": "سارة",
        "order_date": today, "currency": fx["base_curr"], "payment_method": "نقد (كاش)",
        "account_id": fx["cash_acc"], "total_amount": 20000, "paid_amount": 5000,
        "item_mode": "CUSTOM_BESPOKE", "custom_design_title": "فستان دانتل مخصص", "user_id": fx["user_id"],
    })
    ord_id, ord_no = ord_res["id"], ord_res["order_no"]

    # 1. Block over-collection at delivery (16,000 > remaining 15,000)
    over_res = deliver_and_settle_order({"order_id": ord_id, "amount_collected": 16000, "account_id": fx["cash_acc"]})
    assert over_res.get("success") is False, f"Over-collection was not blocked: {over_res}"

    # 2. Issue fabric (3m @ 500 = 1,500) + accrue tailor wage (3,000) -> WIP = 4,500
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id FROM public.production_orders WHERE order_id = %s LIMIT 1;", (ord_id,))
        po_id = cur.fetchone()["id"]
        deduct_fabric(cur, fab_id, "دانتل فرنسي فاخر", 3, "متر", po_id, "أميرة الحراسة", "سارة", warehouse_id=fx["warehouse_id"], created_by=fx["user_id"])
        cur.execute("UPDATE public.production_orders SET tailor_name = 'الخياط طارق', tailor_wage = 3000, stage = 'الفحص والتشطيب النهائي ' WHERE id = %s;", (po_id,))
        refresh_chart_balances_atomic(cur)
    approve_tailor_commission_and_qc({"production_order_id": po_id, "order_no": ord_no, "quality_score": 5.0, "advance_stage": True})

    # 3. Block order cancellation when active WIP / PRODUCTION_CONSUMPTION exists
    cancel_wip_blocked = False
    try:
        cancel_order({"id": ord_id, "reason": "محاولة إلغاء بوجود WIP", "user_id": fx["user_id"]})
    except ValueError:
        cancel_wip_blocked = True
    assert cancel_wip_blocked, "Order cancel with active WIP/PRODUCTION_CONSUMPTION was not blocked!"

    # 4. Block physical SQL DELETE of production_orders with WIP (Migration 010)
    sql_po_del_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.production_orders WHERE id = %s;", (po_id,))
    except psycopg2.Error:
        sql_po_del_blocked = True
    assert sql_po_del_blocked, "Direct SQL DELETE on production_orders with WIP was not blocked!"

    # 5. Valid delivery (15,000) -> WIP=0, COGS=4,500, Cash=20,000
    ok_deliv = deliver_and_settle_order({"order_id": ord_id, "amount_collected": 15000, "account_id": fx["cash_acc"]})
    assert ok_deliv.get("success") is True, f"Valid delivery failed: {ok_deliv}"

    # 6. Liquidate tailor piece-rate dues (3,000) -> ACC-203=0, Cash=17,000, piece_rate_logs=paid
    liq = liquidate_worker_pieces_atomic({"worker_id": "الخياط طارق", "account_id": fx["cash_acc"]})
    assert liq.get("success") is True and Decimal(str(liq["total_amount"])) == Decimal("3000.0000"), f"Liquidation failed: {liq}"
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, labor_acc) == Decimal("0.0000") and _bal(cur, fx["cash_acc"]) == Decimal("17000.0000")
        assert _bal(cur, wip_acc) == Decimal("0.0000") and _bal(cur, cogs_acc) == Decimal("4500.0000")
        cur.execute("SELECT payment_status FROM public.piece_rate_logs WHERE production_order_id = %s;", (po_id,))
        statuses = [r["payment_status"] for r in cur.fetchall()]
        assert statuses and all(s == "paid" for s in statuses)
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"]), f"Radar: {radar}"
    return "over_collect_blocked=True, cancel_wip_blocked=True, sql_po_del_blocked=True, tailor_payout(3k,ACC203=0)=OK, radar=HEALTHY"
