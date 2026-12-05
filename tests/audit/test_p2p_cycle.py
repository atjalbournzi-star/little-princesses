# tests/audit/test_p2p_cycle.py
# P1: Landed Cost Valuation, Partial/Full Bank Settlement Allocation, Over-Payment Block & Status Transitions
# P2: Posted Purchase Immutability (App+SQL), Over-Return Block (120>100) & Partial Debit Note (10 units)

import datetime
import uuid
from decimal import Decimal
import psycopg2
from app import app
from services.pg.db_pool import get_db_cursor
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_purchases_update import update_purchase
from services.pg.pg_purchase_return import return_purchase_items
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_vouchers_reverse import reverse_voucher
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import get_live_fixtures, existing_operational_tables


def _clean_ops():
    with get_db_cursor(commit=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")


def _seed_bank(fx, dt, ref_id, amt=100000):
    add_journal_entry({"date": dt, "ref_type": "Opening", "ref_id": ref_id, "description": f"تمويل افتتاحي {ref_id}", "lines": [{"account_id": fx["bank_acc"], "debit": amt, "credit": 0}, {"account_id": "ACC-302", "debit": 0, "credit": amt}]})


def run_p1_landed_cost_and_settlement():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    _seed_bank(fx, today, "OPEN-P1")
    # 1. Credit purchase: 100 units @ 50 + 500 shipping (Landed Cost = 5,500 -> 55.0000/unit)
    pur = add_purchase({
        "supplier_name": "مورد أقمشة الحرير", "supplier_phone": "773330001",
        "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
        "shipping_cost": "500", "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
        "items": [{"item_name": "حرير طبيعي فاخر", "unit": "متر", "qty": 100, "cost": 50}],
    })
    pur_id = pur["id"]

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT grand_total_yer, payment_status, supplier_id FROM public.purchases WHERE id = %s;", (pur_id,))
        pr = cur.fetchone()
        cur.execute("SELECT quantity, unit_cost FROM public.inventory WHERE name = 'حرير طبيعي فاخر';")
        inv = cur.fetchone()
        cur.execute("SELECT current_balance FROM public.suppliers WHERE id = %s;", (pr["supplier_id"],))
        sup_bal = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["ap_acc"],))
        ap_bal = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["warehouse_acc"],))
        inv_gl = Decimal(str(cur.fetchone()["current_balance"]))

    assert pr["payment_status"] == "Unpaid" and Decimal(str(pr["grand_total_yer"])) == Decimal("5500.0000")
    assert Decimal(str(inv["quantity"])) == Decimal("100.0000") and Decimal(str(inv["unit_cost"])) == Decimal("55.0000")
    assert sup_bal == ap_bal == inv_gl == Decimal("5500.0000")

    # 2. Partial Bank Payment (2,000) allocated to invoice_id -> status becomes Partial
    v1 = add_voucher({
        "voucher_type": "سند صرف", "amount": 2000, "currency": fx["base_curr"],
        "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
        "invoice_id": pur_id, "date": today, "user_id": fx["user_id"],
        "notes": "دفعة أولى للمورد عبر البنك",
    })
    assert v1["invoice_payment_status"] == "Partial"

    # 3. Over-Payment Attempt (4,000 when remaining is 3,500) -> MUST be blocked
    overpay_blocked = False
    try:
        add_voucher({
            "voucher_type": "سند صرف", "amount": 4000, "currency": fx["base_curr"],
            "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
            "invoice_id": pur_id, "date": today, "user_id": fx["user_id"],
        })
    except ValueError:
        overpay_blocked = True
    assert overpay_blocked, "Over-payment on purchase invoice was not blocked!"

    # 4. Final Bank Payment (3,500) -> status becomes Paid, AP = 0, Supplier = 0
    v2 = add_voucher({
        "voucher_type": "سند صرف", "amount": 3500, "currency": fx["base_curr"],
        "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
        "invoice_id": pur_id, "date": today, "user_id": fx["user_id"],
        "notes": "سداد المتبقي بالكامل عبر البنك",
    })
    assert v2["invoice_payment_status"] == "Paid"

    # 5. Reversing final voucher must revert status Paid -> Partial and restore AP/Supplier = 3,500
    reverse_voucher({"id": v2["id"], "reason": "اختبار عكس سند سداد", "user_id": fx["user_id"]})
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT payment_status FROM public.purchases WHERE id = %s;", (pur_id,))
        st_after_rev = cur.fetchone()["payment_status"]
        cur.execute("SELECT current_balance FROM public.suppliers WHERE id = %s;", (pr["supplier_id"],))
        sup_after_rev = Decimal(str(cur.fetchone()["current_balance"]))
    assert st_after_rev == "Partial" and sup_after_rev == Decimal("3500.0000")

    # Re-close to Paid and verify Radar
    v3 = add_voucher({
        "voucher_type": "سند صرف", "amount": 3500, "currency": fx["base_curr"],
        "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
        "invoice_id": pur_id, "date": today, "user_id": fx["user_id"],
    })
    assert v3["invoice_payment_status"] == "Paid"
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT current_balance FROM public.suppliers WHERE id = %s;", (pr["supplier_id"],))
        sup_final = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["ap_acc"],))
        ap_final = Decimal(str(cur.fetchone()["current_balance"]))
    radar = check_accounting_integrity()
    assert sup_final == ap_final == Decimal("0.0000") and radar["overall_status"] == "HEALTHY"
    return "landed_unit=55.0000, status(Unpaid->Partial->Paid->Partial->Paid)=OK, overpay_blocked=True, AP=Sub=0.0000, radar=HEALTHY"


def run_p2_immutability_and_debit_note_return():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    _seed_bank(fx, today, "OPEN-P2")
    pur = add_purchase({
        "supplier_name": "مورد الدانتيل الملكي", "supplier_phone": "773330002",
        "invoice_date": today, "currency": fx["base_curr"], "payment_method": "آجل",
        "shipping_cost": "500", "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
        "items": [{"item_name": "دانتيل ملكي", "unit": "متر", "qty": 100, "cost": 50}],
    })
    pur_id = pur["id"]

    # 1. Negative: Block editing posted purchase (App + Direct SQL) & Hard Delete (Direct SQL)
    app_edit_blocked = False
    try:
        update_purchase({"id": pur_id, "items": [{"item_name": "دانتيل ملكي", "qty": 50, "cost": 50}]})
    except ValueError:
        app_edit_blocked = True

    sql_edit_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.purchases SET grand_total_yer = 1000 WHERE id = %s;", (pur_id,))
    except psycopg2.Error:
        sql_edit_blocked = True

    sql_del_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.purchases WHERE id = %s;", (pur_id,))
    except psycopg2.Error:
        sql_del_blocked = True

    sql_item_del_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.purchase_items WHERE purchase_id = %s;", (pur_id,))
    except psycopg2.Error:
        sql_item_del_blocked = True

    # 2. Negative: Block returning 120 units when only 100 were purchased
    over_return_blocked = False
    try:
        return_purchase_items({"purchase_id": pur_id, "item_name": "دانتيل ملكي", "qty": 120, "return_date": today})
    except ValueError:
        over_return_blocked = True

    assert app_edit_blocked and sql_edit_blocked and sql_del_blocked and sql_item_del_blocked and over_return_blocked, (
        f"P2 guards failed: app_edit={app_edit_blocked}, sql_edit={sql_edit_blocked}, sql_del={sql_del_blocked}, item_del={sql_item_del_blocked}, over_ret={over_return_blocked}"
    )

    # 3. Partial Purchase Return / Debit Note for 10 damaged units via HTTP API (/api/purchases/return)
    app.testing = True
    token = generate_auth_token({"id": fx["user"]["id"], "username": fx["user"]["username"], "role": fx["user"]["role"]})
    resp = app.test_client().post(
        "/api/purchases/return",
        json={"purchase_id": pur_id, "item_name": "دانتيل ملكي", "qty": 10, "return_date": today, "reason": "10 وحدات تالفة"},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": f"AUDIT-DN-10-{uuid.uuid4().hex[:6]}"},
    )
    body = resp.get_json(silent=True) or {}
    assert resp.status_code == 200 and body.get("success") is True, f"Debit Note API failed: {resp.status_code} {body}"
    dn = body["data"]
    assert Decimal(str(dn["returned_total_yer"])) == Decimal("550.0000") and Decimal(str(dn["remaining_yer"])) == Decimal("4950.0000")

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT quantity, unit_cost FROM public.inventory WHERE name = 'دانتيل ملكي';")
        inv = cur.fetchone()
        cur.execute("SELECT current_balance FROM public.suppliers WHERE name = 'مورد الدانتيل الملكي';")
        sup_bal = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["ap_acc"],))
        ap_bal = Decimal(str(cur.fetchone()["current_balance"]))
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (fx["warehouse_acc"],))
        inv_gl = Decimal(str(cur.fetchone()["current_balance"]))

    assert Decimal(str(inv["quantity"])) == Decimal("90.0000") and Decimal(str(inv["unit_cost"])) == Decimal("55.0000")
    assert sup_bal == ap_bal == inv_gl == Decimal("4950.0000")

    # 4. Pay net remaining (4,950) -> invoice transitions to Paid, AP=0, Radar=HEALTHY
    v_net = add_voucher({
        "voucher_type": "سند صرف", "amount": 4950, "currency": fx["base_curr"],
        "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
        "invoice_id": pur_id, "date": today, "user_id": fx["user_id"],
    })
    assert v_net["invoice_payment_status"] == "Paid"
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "posted_lock(app+sql+items)=True, over_return_120_blocked=True, debit_note_10x55=550.0000, rem_inv=90(4950)=GL, net_paid=Paid, radar=HEALTHY"
