# tests/audit/test_ar_aging_credit_alloc.py
# Wave 34 Permanent Audit Check #54 (AR1): Credit Limits, Multi-Invoice Allocation & 5-Bucket AR/AP Aging
# Architectural Standards: Strictly <= 200 lines, 100% ROLLBACK-ONLY (ZERO_POLLUTION=True)

from decimal import Decimal
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_credit_guard import assert_customer_credit_limit, update_party_credit_settings
from services.pg.pg_payment_allocations import allocate_payment, release_allocations_for_payment, list_payment_allocations
from services.pg.pg_aging_reports import get_ar_aging_report_pg, get_ap_aging_report_pg
from services.pg.account_resolver import (
    resolve_receivables_account, resolve_payables_account,
    resolve_sales_revenue_account, resolve_inventory_account, resolve_cash_account_by_currency,
)


def _assert_raises(fn, label):
    try:
        fn()
    except Exception:
        return
    raise AssertionError(f"Expected guard rejection for: {label}")


def _post_gl(cur, jid, jdate, dr_acc, cr_acc, amt, ref_type, ref_id, uid):
    post_journal_entry_atomic(
        cur, entry_id=jid, entry_no=jid, entry_date=jdate,
        description=f"AR1 {jid}", debit_account_id=dr_acc, credit_account_id=cr_acc,
        amount=amt, total_amount=amt, base_amount=amt, ref_type=ref_type, ref_id=ref_id,
        currency="YER", exchange_rate=Decimal("1.000000"), created_by=uid,
        lines=[(dr_acc, f"DR {jid}", amt, DEC_0, amt, DEC_0), (cr_acc, f"CR {jid}", DEC_0, amt, DEC_0, amt)],
    )


def run_ar1_aging_credit_limits_and_alloc():
    """100% ROLLBACK-ONLY verification of Credit Limits, Multi-Invoice Allocation & 5-Bucket AR/AP GL Aging."""
    as_of = "2099-06-30"
    with get_db_cursor(commit=False) as cur:
        try:
            cur.execute("SELECT id FROM public.users ORDER BY id ASC LIMIT 1;")
            uid = (cur.fetchone() or {}).get("id")
            ar_acc = resolve_receivables_account(cur)
            ap_acc = resolve_payables_account(cur)
            rev_acc = resolve_sales_revenue_account(cur)
            inv_acc = resolve_inventory_account(cur)
            cash_acc = resolve_cash_account_by_currency(cur, "YER")

            for m_str, end_d in (("02", "28"), ("03", "31"), ("04", "30"), ("05", "31"), ("06", "30")):
                cur.execute(
                    "INSERT INTO public.fiscal_periods (period_key, start_date, end_date, is_locked, notes) "
                    "VALUES (%s, %s::date, %s::date, FALSE, 'AR1 Rollback-Only') "
                    "ON CONFLICT (tenant_id, period_key) DO UPDATE SET is_locked = FALSE;",
                    (f"2099-{m_str}", f"2099-{m_str}-01", f"2099-{m_str}-{end_d}"),
                )

            cur.execute(
                "INSERT INTO public.customers (id, name, phone, current_balance, credit_limit, payment_terms_days, status) "
                "VALUES ('AR1-C1', 'عميل ائتمان AR1', '779954001', 10000.0000, 50000.0000, 15, 'Active'), "
                "('AR1-C2', 'عميل بلا حد AR1', '779954002', 0.0000, NULL, 0, 'Active');"
            )
            cur.execute(
                "INSERT INTO public.suppliers (id, name, phone, current_balance, credit_limit, payment_terms_days, is_active) "
                "VALUES ('AR1-S1', 'مورد AR1', '779954003', 0.0000, 100000.0000, 10, TRUE);"
            )

            chk = assert_customer_credit_limit(cur, "AR1-C1", Decimal("40000.0000"))
            assert chk and chk["projected_balance"] == Decimal("50000.0000")
            _assert_raises(lambda: assert_customer_credit_limit(cur, "AR1-C1", Decimal("40001.0000")), "Credit limit breach")
            assert assert_customer_credit_limit(cur, "AR1-C2", Decimal("999999.0000")) is None
            upd = update_party_credit_settings("customer", "AR1-C1", {"credit_limit": "75000.0000", "payment_terms_days": 20}, actor=uid, cur=cur)
            assert to_dec(upd["credit_limit"]) == Decimal("75000.0000") and upd["payment_terms_days"] == 20

            ar_specs = [
                ("AR1-O1", "2099-06-20", "2099-07-05", Decimal("1000.0000")),
                ("AR1-O2", "2099-05-25", "2099-06-15", Decimal("2000.0000")),
                ("AR1-O3", "2099-04-20", "2099-05-15", Decimal("3000.0000")),
                ("AR1-O4", "2099-03-20", "2099-04-15", Decimal("4000.0000")),
                ("AR1-O5", "2099-02-01", "2099-03-01", Decimal("5000.0000")),
            ]
            for oid, odate, ddate, amt in ar_specs:
                cur.execute(
                    "INSERT INTO public.orders (id, order_no, customer_id, order_date, due_date, currency, exchange_rate, "
                    "subtotal, discount, tax, total_amount, paid_amount, base_amount, payment_status, production_status, status) "
                    "VALUES (%s, %s, 'AR1-C1', %s::date, %s::date, 'YER', 1.000000, %s, 0, 0, %s, 0, %s, 'Unpaid', 'Delivered', 'delivered');",
                    (oid, oid, odate, ddate, amt, amt, amt),
                )
                _post_gl(cur, f"JV-{oid}", odate, ar_acc, rev_acc, amt, "SalesDelivery", oid, uid)

            cur.execute(
                "INSERT INTO public.payments (id, payment_no, customer_id, payment_type, amount, currency, exchange_rate, "
                "base_amount, payment_method, account_id, target_account_id, date, status, party_name) "
                "VALUES ('AR1-RV1', 'AR1-RV1', 'AR1-C1', 'Receipt', 3500.0000, 'YER', 1.000000, 3500.0000, 'نقد (كاش)', %s, %s, '2099-06-25'::date, 'Confirmed', 'عميل ائتمان AR1');",
                (cash_acc, ar_acc),
            )
            _post_gl(cur, "JV-AR1-RV1", "2099-06-25", cash_acc, ar_acc, Decimal("3500.0000"), "Payment", "AR1-RV1", uid)

            _assert_raises(
                lambda: allocate_payment({"payment_id": "AR1-RV1", "allocations": [{"invoice_id": "AR1-O5", "allocated_amount": 3600}]}, actor=uid, cur=cur),
                "Voucher over-allocation",
            )
            _assert_raises(
                lambda: allocate_payment({"payment_id": "AR1-RV1", "allocations": [{"invoice_id": "AR1-O1", "allocated_amount": 1200}]}, actor=uid, cur=cur),
                "Invoice over-allocation",
            )
            res_ar = allocate_payment({
                "payment_id": "AR1-RV1",
                "allocations": [
                    {"invoice_id": "AR1-O1", "allocated_amount": 400},
                    {"invoice_id": "AR1-O2", "allocated_amount": 1000},
                    {"invoice_id": "AR1-O3", "allocated_amount": 1600},
                ],
            }, actor=uid, cur=cur)
            assert res_ar["allocated_count"] == 3 and len(list_payment_allocations({"payment_id": "AR1-RV1"}, cur=cur)) == 3

            cur.execute("SAVEPOINT sp_del_restrict;")
            _assert_raises(lambda: cur.execute("DELETE FROM public.payments WHERE id = 'AR1-RV1';"), "ON DELETE RESTRICT")
            cur.execute("ROLLBACK TO SAVEPOINT sp_del_restrict;")

            ar_rep = get_ar_aging_report_pg({"as_of_date": as_of}, cur=cur)
            assert ar_rep["is_reconciled"] and to_dec(ar_rep["gl_diff"]) == DEC_0, f"AR GL mismatch: {ar_rep}"
            c1_row = next(r for r in ar_rep["rows"] if r["party_id"] == "AR1-C1")
            assert to_dec(c1_row["current"]) == Decimal("600.0000") and to_dec(c1_row["1_30"]) == Decimal("1000.0000")
            assert to_dec(c1_row["31_60"]) == Decimal("1400.0000") and to_dec(c1_row["61_90"]) == Decimal("4000.0000")
            assert to_dec(c1_row["90_plus"]) == Decimal("5000.0000") and to_dec(c1_row["unallocated_credits"]) == Decimal("500.0000")

            assert release_allocations_for_payment(cur, "AR1-RV1") == 3
            cur.execute("SELECT paid_amount, payment_status FROM public.orders WHERE id = 'AR1-O1';")
            o1 = cur.fetchone()
            assert to_dec(o1["paid_amount"]) == DEC_0 and o1["payment_status"] == "Unpaid"

            ap_specs = [
                ("AR1-P1", "2099-06-22", "2099-07-05", Decimal("1500.0000")),
                ("AR1-P2", "2099-05-20", "2099-06-15", Decimal("2500.0000")),
                ("AR1-P3", "2099-04-20", "2099-05-15", Decimal("3500.0000")),
                ("AR1-P4", "2099-03-20", "2099-04-15", Decimal("4500.0000")),
                ("AR1-P5", "2099-02-01", "2099-03-01", Decimal("5500.0000")),
            ]
            for pid, idate, ddate, amt in ap_specs:
                cur.execute(
                    "INSERT INTO public.purchases (id, invoice_no, supplier_id, supplier_name, invoice_date, due_date, "
                    "currency, exchange_rate, original_amount, discount, amount_yer, shipping_cost, transfer_fee, "
                    "tax_amount, grand_total_yer, receipt_status, payment_status) "
                    "VALUES (%s, %s, 'AR1-S1', 'مورد AR1', %s::date, %s::date, 'YER', 1.000000, %s, 0, %s, 0, 0, 0, %s, 'Received', 'Unpaid');",
                    (pid, pid, idate, ddate, amt, amt, amt),
                )
                _post_gl(cur, f"JV-{pid}", idate, inv_acc, ap_acc, amt, "Purchase", pid, uid)

            cur.execute(
                "INSERT INTO public.payments (id, payment_no, supplier_id, payment_type, amount, currency, exchange_rate, "
                "base_amount, payment_method, account_id, target_account_id, date, status, party_name) "
                "VALUES ('AR1-PV1', 'AR1-PV1', 'AR1-S1', 'Payment', 6000.0000, 'YER', 1.000000, 6000.0000, 'نقد (كاش)', %s, %s, '2099-06-25'::date, 'Confirmed', 'مورد AR1');",
                (cash_acc, ap_acc),
            )
            _post_gl(cur, "JV-AR1-PV1", "2099-06-25", ap_acc, cash_acc, Decimal("6000.0000"), "Payment", "AR1-PV1", uid)
            res_ap = allocate_payment({"payment_id": "AR1-PV1", "mode": "fifo"}, actor=uid, cur=cur)
            assert res_ap["allocated_count"] == 2

            ap_rep = get_ap_aging_report_pg({"as_of_date": as_of}, cur=cur)
            assert ap_rep["is_reconciled"] and to_dec(ap_rep["gl_diff"]) == DEC_0, f"AP GL mismatch: {ap_rep}"
            s1_row = next(r for r in ap_rep["rows"] if r["party_id"] == "AR1-S1")
            assert to_dec(s1_row["90_plus"]) == DEC_0 and to_dec(s1_row["61_90"]) == Decimal("4000.0000")
            assert to_dec(s1_row["31_60"]) == Decimal("3500.0000") and to_dec(s1_row["1_30"]) == Decimal("2500.0000")
            assert to_dec(s1_row["current"]) == Decimal("1500.0000")
        finally:
            cur.connection.rollback()

    return "CreditGuard(cap+NULL)+3InvAlloc(manual+FIFO+overalloc+restrict+rev)+AR/AP_5Buckets_GL_Diff=0.0000(ROLLBACK-ONLY)"
