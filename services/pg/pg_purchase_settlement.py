# services/pg/pg_purchase_settlement.py
# Purchase Invoice Payment Allocation, Over-Payment Guard, and Status Synchronization

from .db_pool import clean_str
from .decimal_math import DEC_0, to_dec


def resolve_purchase_for_voucher(cur, data):
    """Resolves a target purchase invoice from voucher payload (invoice_id / purchase_id / bill_no)."""
    ref = clean_str(
        data.get("invoice_id") or data.get("purchase_id")
        or data.get("bill_no") or data.get("invoice_no") or ""
    )
    if not ref:
        return None
    cur.execute(
        "SELECT id, invoice_no, supplier_id, supplier_name, grand_total_yer, receipt_status, payment_status "
        "FROM public.purchases WHERE id = %s OR invoice_no = %s LIMIT 1 FOR UPDATE;",
        (ref, ref),
    )
    row = cur.fetchone()
    if not row:
        raise ValueError(f"فاتورة المشتريات المحددة للسداد ({ref}) غير موجودة")
    if row.get("receipt_status") == "Cancelled":
        raise ValueError(f"لا يمكن ربط سداد بفاتورة مشتريات ملغاة ({row['invoice_no']})")
    return dict(row)


def get_purchase_settlement_summary(cur, purchase_id, exclude_payment_id=None):
    """Calculates exact Decimal settlement totals (grand_total, returned, paid, net_payable, remaining)."""
    cur.execute(
        "SELECT id, invoice_no, grand_total_yer, receipt_status, payment_status "
        "FROM public.purchases WHERE id = %s LIMIT 1;",
        (purchase_id,),
    )
    pur = cur.fetchone()
    if not pur:
        raise ValueError(f"فاتورة المشتريات ({purchase_id}) غير موجودة")

    grand_total = to_dec(pur.get("grand_total_yer"))

    cur.execute(
        "SELECT COALESCE(SUM(ABS(total_cost)), 0) AS ret_yer "
        "FROM public.inventory_transactions "
        "WHERE reference_id = %s AND transaction_type = 'PURCHASE_RETURN';",
        (purchase_id,),
    )
    returned_yer = to_dec((cur.fetchone() or {}).get("ret_yer"))

    if exclude_payment_id:
        cur.execute(
            "SELECT COALESCE(SUM(base_amount), 0) AS paid_yer "
            "FROM public.payments "
            "WHERE invoice_id = %s AND payment_type = 'Payment' "
            "  AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed') "
            "  AND id != %s;",
            (purchase_id, exclude_payment_id),
        )
    else:
        cur.execute(
            "SELECT COALESCE(SUM(base_amount), 0) AS paid_yer "
            "FROM public.payments "
            "WHERE invoice_id = %s AND payment_type = 'Payment' "
            "  AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed');",
            (purchase_id,),
        )
    paid_yer = to_dec((cur.fetchone() or {}).get("paid_yer"))
    net_payable = max(DEC_0, to_dec(grand_total - returned_yer))
    remaining = max(DEC_0, to_dec(net_payable - paid_yer))
    return {
        "purchase_id": pur["id"],
        "invoice_no": pur["invoice_no"],
        "receipt_status": pur.get("receipt_status"),
        "grand_total_yer": grand_total,
        "returned_yer": returned_yer,
        "net_payable_yer": net_payable,
        "paid_yer": paid_yer,
        "remaining_yer": remaining,
    }


def assert_purchase_payment_within_due(cur, purchase_id, pay_base_amt, exclude_payment_id=None):
    """Blocks over-payment beyond the remaining unpaid net balance of a purchase invoice."""
    summary = get_purchase_settlement_summary(cur, purchase_id, exclude_payment_id=exclude_payment_id)
    pay_dec = to_dec(pay_base_amt)
    if pay_dec > summary["remaining_yer"]:
        raise ValueError(
            f"مبلغ السداد ({pay_dec}) يتجاوز الرصيد المتبقي على الفاتورة {summary['invoice_no']} ({summary['remaining_yer']})"
        )
    return summary


def sync_purchase_payment_status(cur, purchase_id):
    """Recomputes and updates purchases.payment_status (Unpaid -> Partial -> Paid) atomically."""
    if not purchase_id:
        return None
    summary = get_purchase_settlement_summary(cur, purchase_id)
    if summary.get("receipt_status") == "Cancelled":
        return "Cancelled"
    if summary["net_payable_yer"] == DEC_0 or summary["remaining_yer"] == DEC_0:
        new_status = "Paid"
    elif summary["paid_yer"] > DEC_0:
        new_status = "Partial"
    else:
        new_status = "Unpaid"
    cur.execute(
        "UPDATE public.purchases SET payment_status = %s WHERE id = %s;",
        (new_status, purchase_id),
    )
    return new_status
