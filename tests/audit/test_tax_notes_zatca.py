"""
tests/audit/test_tax_notes_zatca.py
Wave 20B Audit Test (ZATCA2): Credit/Debit Tax Notes GL Posting (ACC-104/401/204),
Customer AR Sync, VAT Return Reconciliation, Over-Credit Guard, Immutability Trigger,
TLV QR Roundtrip & RLS Tenant Isolation (Zero DB Pollution).
"""

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.pg.db_pool import get_db_cursor, today_str
from services.pg.decimal_math import to_dec
from services.pg.pg_tax_notes import create_tax_note, get_tax_note_detail
from services.pg.pg_vat import get_vat_return_report_pg
from services.pg.zatca_tlv import decode_zatca_tlv
from tests.audit.audit_helpers import clean_operational_tables, expect_guard_error, get_account_balance, get_live_fixtures


def run_zatca2_tax_credit_debit_notes():
    clean_operational_tables()
    today = today_str()
    period_key = today[:7]
    saved_period = None
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT is_locked, locked_by, locked_at, notes FROM public.fiscal_periods WHERE period_key = %s;",
            (period_key,),
        )
        row = cur.fetchone()
        if row and row["is_locked"]:
            saved_period = dict(row)
            cur.execute(
                "UPDATE public.fiscal_periods SET is_locked = FALSE, locked_by = NULL, locked_at = NULL WHERE period_key = %s;",
                (period_key,),
            )
    try:
        with get_db_cursor(commit=True) as cur:
            fx = get_live_fixtures(cur)
            base_curr, cust_id = fx["base_curr"], "CUST-Z2-TEST"
            ord_id, ord_no = "ORD-Z2-TEST", "ORD-Z2-0001"
            cur.execute(
                "INSERT INTO public.customers (id, name, phone, current_balance, status) VALUES (%s, %s, %s, 0.0000, 'Active');",
                (cust_id, "عميل اختبار ZATCA2", "770009988"),
            )
            cur.execute(
                "INSERT INTO public.orders (id, order_no, customer_id, order_date, currency, exchange_rate, "
                "subtotal, discount, tax, total_amount, paid_amount, base_amount, status) "
                "VALUES (%s, %s, %s, %s::date, %s, 1.000000, 1000.0000, 0.0000, 150.0000, 1150.0000, 0.0000, 1150.0000, 'Delivered');",
                (ord_id, ord_no, cust_id, today, base_curr),
            )

        cn = create_tax_note({
            "original_order_id": ord_id, "note_type": "CREDIT_NOTE", "net_amount": "200",
            "tax_category": "STANDARD", "tax_rate": "0.15", "note_date": today, "reason": "مرتجع جزئي اختباري ZATCA2",
        })["note"]
        assert cn["note_no"].startswith("CN-") and to_dec(cn["tax_amount"]) == Decimal("30.0000") and to_dec(cn["total_amount"]) == Decimal("230.0000")
        dec_cn = decode_zatca_tlv(cn["tlv_qr_base64"])
        assert dec_cn["total_with_vat"] == "230.00" and dec_cn["vat_amount"] == "30.00"

        dn = create_tax_note({
            "original_order_id": ord_id, "note_type": "DEBIT_NOTE", "net_amount": "100",
            "tax_category": "STANDARD", "tax_rate": "0.15", "note_date": today, "reason": "رسوم تطريز إضافية ZATCA2",
        })["note"]
        assert dn["note_no"].startswith("TDN-") and to_dec(dn["total_amount"]) == Decimal("115.0000")

        with get_db_cursor(commit=False) as cur:
            ar_bal, rev_bal, vat_bal = get_account_balance(cur, fx["ar_acc"]), get_account_balance(cur, fx["rev_acc"]), get_account_balance(cur, "ACC-204")
            cur.execute("SELECT current_balance FROM public.customers WHERE id = %s;", (cust_id,))
            cust_bal = to_dec(cur.fetchone()["current_balance"])
        assert ar_bal == Decimal("-115.0000") and cust_bal == Decimal("-115.0000"), f"AR mismatch: {ar_bal}/{cust_bal}"
        assert rev_bal == Decimal("-100.0000") and vat_bal == Decimal("-15.0000"), f"Rev/VAT mismatch: {rev_bal}/{vat_bal}"
        assert get_tax_note_detail(cn["id"])["note"]["note_no"] == cn["note_no"]

        vr = get_vat_return_report_pg({"start_date": today, "end_date": today})
        assert vr["is_reconciled"] and vr["credit_notes_vat"] == 30.0 and vr["debit_notes_vat"] == 15.0, f"VAT recon failed: {vr}"

        ok_over, m1 = expect_guard_error(lambda: create_tax_note({"original_order_id": ord_id, "note_type": "CREDIT_NOTE", "net_amount": "900", "reason": "تجاوز"}), "over-credit > invoice total")
        ok_rsn, m2 = expect_guard_error(lambda: create_tax_note({"original_order_id": ord_id, "note_type": "DEBIT_NOTE", "net_amount": "10", "reason": ""}), "empty reason")
        assert ok_over and ok_rsn, f"{m1} | {m2}"

        def _try_del():
            with get_db_cursor(commit=True) as c2:
                c2.execute("DELETE FROM public.tax_notes WHERE id = %s;", (cn["id"],))
        def _try_upd():
            with get_db_cursor(commit=True) as c2:
                c2.execute("UPDATE public.tax_notes SET subtotal = 999.0000, total_amount = 1149.0000 WHERE id = %s;", (cn["id"],))
        ok_del, m3 = expect_guard_error(_try_del, "DELETE posted tax_note")
        ok_upd, m4 = expect_guard_error(_try_upd, "UPDATE posted tax_note")
        assert ok_del and ok_upd, f"{m3} | {m4}"

        with get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SET LOCAL ROLE lp_app_tenant;")
            cur.execute("SET LOCAL app.current_tenant_id = 'TENANT-ISOLATION-CHECK';")
            cur.execute("SELECT COUNT(*) AS cnt FROM public.tax_notes;")
            other_cnt = int(cur.fetchone()["cnt"])
        assert other_cnt == 0, f"RLS leak! Other tenant saw {other_cnt} tax_notes"
        return "CN+TDN GL/AR/VAT balanced (diff=0.0) + TLV QR + over-credit/reason/immutability/RLS guards passed"
    finally:
        if saved_period:
            with get_db_cursor(commit=True) as cur:
                cur.execute(
                    "UPDATE public.fiscal_periods SET is_locked = %s, locked_by = %s, locked_at = %s, notes = %s WHERE period_key = %s;",
                    (saved_period["is_locked"], saved_period["locked_by"], saved_period["locked_at"], saved_period["notes"], period_key),
                )


if __name__ == "__main__":
    print("[PASS] ZATCA2:", run_zatca2_tax_credit_debit_notes())
