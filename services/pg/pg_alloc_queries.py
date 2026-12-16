# services/pg/pg_alloc_queries.py
# Shared SQL Queries & FIFO Candidate Resolvers for Payment Allocations (<= 220 lines)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, DEC_6, to_dec

RECEIPT_TYPES = ("receipt", "سند_قبض")
PAYMENT_TYPES = ("payment", "سند_صرف")
INACTIVE_STATUSES = ("cancelled", "reversed", "ملغي", "ملغى")


def classify_voucher_type(raw_type):
    low = clean_str(raw_type).lower()
    if low in RECEIPT_TYPES:
        return "order"
    if low in PAYMENT_TYPES:
        return "purchase"
    raise ValueError(f"نوع السند غير مدعوم للتخصيص: {raw_type}")


def get_purchase_allocated_totals(cur, purchase_id, base_curr, inv_curr, inv_rate, exclude_payment_id=None):
    """Returns (paid_yer, paid_orig) combining payment_allocations + legacy unallocated direct payments."""
    sql_alloc = (
        "SELECT COALESCE(SUM(pa.allocated_base_amount), 0) AS paid_yer, "
        "COALESCE(SUM(CASE WHEN UPPER(COALESCE(p.currency, %s)) = %s THEN pa.allocated_amount "
        "ELSE CASE WHEN %s > 0 THEN pa.allocated_base_amount / %s ELSE pa.allocated_amount END END), 0) AS paid_orig "
        "FROM public.payment_allocations pa JOIN public.payments p ON p.id = pa.payment_id "
        "WHERE pa.invoice_type = 'purchase' AND pa.invoice_id = %s "
        "AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')"
    )
    args = [base_curr, inv_curr, inv_rate, inv_rate, purchase_id]
    if exclude_payment_id:
        sql_alloc += " AND p.id != %s;"
        args.append(exclude_payment_id)
    else:
        sql_alloc += ";"
    cur.execute(sql_alloc, tuple(args))
    a_row = cur.fetchone() or {}

    sql_leg = (
        "SELECT COALESCE(SUM(p.base_amount), 0) AS paid_yer, "
        "COALESCE(SUM(CASE WHEN UPPER(COALESCE(p.currency, %s)) = %s THEN p.amount "
        "ELSE CASE WHEN %s > 0 THEN p.base_amount / %s ELSE p.amount END END), 0) AS paid_orig "
        "FROM public.payments p "
        "WHERE p.invoice_id = %s AND p.payment_type IN ('Payment', 'سند_صرف') "
        "AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed') "
        "AND NOT EXISTS (SELECT 1 FROM public.payment_allocations pa WHERE pa.payment_id = p.id)"
    )
    l_args = [base_curr, inv_curr, inv_rate, inv_rate, purchase_id]
    if exclude_payment_id:
        sql_leg += " AND p.id != %s;"
        l_args.append(exclude_payment_id)
    else:
        sql_leg += ";"
    cur.execute(sql_leg, tuple(l_args))
    l_row = cur.fetchone() or {}
    return (
        to_dec(to_dec(a_row.get("paid_yer")) + to_dec(l_row.get("paid_yer"))),
        to_dec(to_dec(a_row.get("paid_orig")) + to_dec(l_row.get("paid_orig"))),
    )


def build_order_open_info(ord_row, base_curr):
    tot = to_dec(ord_row.get("total_amount"))
    paid = to_dec(ord_row.get("paid_amount"))
    rate = to_dec(ord_row.get("exchange_rate") or 1, DEC_6)
    rate = rate if rate > DEC_0 else Decimal("1.000000")
    rem_orig = max(DEC_0, to_dec(tot - paid))
    return {
        "id": ord_row["id"], "party_id": ord_row.get("customer_id"),
        "currency": clean_str(ord_row.get("currency") or base_curr).upper(),
        "rate": rate, "total_orig": tot, "paid_orig": paid,
        "rem_orig": rem_orig, "rem_base": to_dec(rem_orig * rate),
    }


def select_fifo_candidate_ids(cur, inv_type, party_id):
    if not party_id:
        raise ValueError("يجب ربط السند بعميل أو مورد لاستخدام التخصيص التلقائي (FIFO)")
    if inv_type == "order":
        cur.execute(
            "SELECT o.id FROM public.orders o LEFT JOIN public.customers c ON c.id = o.customer_id "
            "WHERE o.customer_id = %s AND LOWER(COALESCE(o.status, '')) NOT IN ('cancelled', 'returned', 'ملغي', 'ملغى') "
            "AND (COALESCE(o.total_amount, 0) - COALESCE(o.paid_amount, 0)) > 0 "
            "ORDER BY COALESCE(o.due_date, o.order_date + COALESCE(c.payment_terms_days, 0)) ASC, o.id ASC;",
            (party_id,),
        )
    else:
        cur.execute(
            "SELECT p.id FROM public.purchases p LEFT JOIN public.suppliers s ON s.id = p.supplier_id "
            "WHERE p.supplier_id = %s AND LOWER(COALESCE(p.receipt_status, '')) NOT IN ('cancelled', 'ملغي', 'ملغى') "
            "AND COALESCE(p.payment_status, 'Unpaid') != 'Paid' "
            "ORDER BY COALESCE(p.due_date, p.invoice_date + COALESCE(s.payment_terms_days, 0)) ASC, p.id ASC;",
            (party_id,),
        )
    return [r["id"] for r in (cur.fetchall() or [])]


def list_payment_allocations_query(params=None, cur=None):
    """Lists payment allocations filtered by optional payment_id, invoice_type, or invoice_id."""
    p = params or {}
    pay_id = clean_str(p.get("payment_id") or "") or None
    inv_type = clean_str(p.get("invoice_type") or "") or None
    inv_id = clean_str(p.get("invoice_id") or "") or None

    def _run(c):
        c.execute(
            "SELECT id, payment_id, invoice_type, invoice_id, allocated_amount, allocated_base_amount, notes, created_by, created_at "
            "FROM public.payment_allocations "
            "WHERE (%s::text IS NULL OR payment_id = %s) "
            "AND (%s::text IS NULL OR invoice_type = %s) "
            "AND (%s::text IS NULL OR invoice_id = %s) "
            "ORDER BY created_at DESC, id ASC;",
            (pay_id, pay_id, inv_type, inv_type, inv_id, inv_id),
        )
        return [
            {
                **dict(r),
                "allocated_amount": float(to_dec(r["allocated_amount"])),
                "allocated_base_amount": float(to_dec(r["allocated_base_amount"])),
                "created_at": str(r["created_at"]) if r.get("created_at") else None,
            }
            for r in (c.fetchall() or [])
        ]

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)


def update_order_payment_progress(cur, order_id, new_paid, total_amount):
    """Updates paid_amount & payment_status on delivered/active orders under controlled O2C transition guard."""
    np_dec = max(DEC_0, to_dec(new_paid))
    nt_dec = to_dec(total_amount)
    new_st = "Paid" if np_dec >= nt_dec and nt_dec > DEC_0 else ("Partial" if np_dec > DEC_0 else "Unpaid")
    cur.execute("SET LOCAL app.allow_order_transition = 'on';")
    try:
        cur.execute(
            "UPDATE public.orders SET paid_amount = %s, payment_status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (np_dec, new_st, order_id),
        )
    finally:
        cur.execute("SET LOCAL app.allow_order_transition = 'off';")
    return new_st
