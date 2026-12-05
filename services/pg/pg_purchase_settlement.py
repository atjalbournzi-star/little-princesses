# services/pg/pg_purchase_settlement.py
# Purchase Invoice Multi-Currency Payment Allocation, Over-Payment Guard, Status Sync & Realized FX (IAS 21)

from decimal import Decimal
from .db_pool import clean_str
from .decimal_math import DEC_0, DEC_4, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines


def resolve_purchase_for_voucher(cur, data):
    """Resolves a target purchase invoice from voucher payload (invoice_id / purchase_id / bill_no)."""
    ref = clean_str(
        data.get("invoice_id") or data.get("purchase_id")
        or data.get("bill_no") or data.get("invoice_no") or ""
    )
    if not ref:
        return None
    cur.execute(
        "SELECT id, invoice_no, supplier_id, supplier_name, currency, exchange_rate, "
        "original_amount, discount, shipping_cost, transfer_fee, COALESCE(tax_amount, 0) AS tax_amount, grand_total_yer, receipt_status, payment_status "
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
    """Calculates exact Decimal settlement totals in both base (YER) and invoice foreign currency."""
    base_curr = resolve_base_currency(cur)
    cur.execute(
        "SELECT id, invoice_no, currency, exchange_rate, original_amount, discount, "
        "shipping_cost, transfer_fee, COALESCE(tax_amount, 0) AS tax_amount, grand_total_yer, receipt_status, payment_status "
        "FROM public.purchases WHERE id = %s LIMIT 1;",
        (purchase_id,),
    )
    pur = cur.fetchone()
    if not pur:
        raise ValueError(f"فاتورة المشتريات ({purchase_id}) غير موجودة")

    inv_curr = clean_str(pur.get("currency") or base_curr).upper()
    inv_rate = to_dec(pur.get("exchange_rate") or 1, DEC_6)
    if inv_rate <= DEC_0:
        inv_rate = Decimal("1.000000")
    is_fx = inv_curr != base_curr
    grand_total = to_dec(pur.get("grand_total_yer"))
    net_orig_calc = max(
        DEC_0,
        to_dec(
            (to_dec(pur.get("original_amount")) + to_dec(pur.get("shipping_cost")) + to_dec(pur.get("transfer_fee")) + to_dec(pur.get("tax_amount")))
            - to_dec(pur.get("discount"))
        ),
    )
    grand_orig = (net_orig_calc if net_orig_calc > DEC_0 else to_dec(grand_total / inv_rate)) if is_fx else grand_total

    cur.execute(
        "SELECT COALESCE(SUM(ABS(total_cost)), 0) AS ret_yer "
        "FROM public.inventory_transactions "
        "WHERE reference_id = %s AND transaction_type = 'PURCHASE_RETURN';",
        (purchase_id,),
    )
    returned_yer = to_dec((cur.fetchone() or {}).get("ret_yer"))
    returned_orig = to_dec(returned_yer / inv_rate) if is_fx else returned_yer

    sql_pay = (
        "SELECT COALESCE(SUM(base_amount), 0) AS paid_yer, "
        "COALESCE(SUM(CASE WHEN UPPER(COALESCE(currency, %s)) = %s THEN amount "
        "ELSE CASE WHEN %s > 0 THEN base_amount / %s ELSE amount END END), 0) AS paid_orig "
        "FROM public.payments WHERE invoice_id = %s AND payment_type = 'Payment' "
        "AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed')"
    )
    args = [base_curr, inv_curr, inv_rate, inv_rate, purchase_id]
    if exclude_payment_id:
        sql_pay += " AND id != %s;"
        args.append(exclude_payment_id)
    else:
        sql_pay += ";"
    cur.execute(sql_pay, tuple(args))
    prow = cur.fetchone() or {}
    paid_yer = to_dec(prow.get("paid_yer"))
    paid_orig = to_dec(prow.get("paid_orig"))

    net_payable_yer = max(DEC_0, to_dec(grand_total - returned_yer))
    net_payable_orig = max(DEC_0, to_dec(grand_orig - returned_orig))
    remaining_orig = max(DEC_0, to_dec(net_payable_orig - paid_orig))
    if is_fx:
        paid_hist_yer = to_dec(paid_orig * inv_rate)
        remaining_yer = DEC_0 if remaining_orig <= DEC_4 else max(DEC_0, to_dec(net_payable_yer - paid_hist_yer))
        if remaining_orig <= DEC_4:
            remaining_orig = DEC_0
    else:
        remaining_yer = max(DEC_0, to_dec(net_payable_yer - paid_yer))

    return {
        "purchase_id": pur["id"], "invoice_no": pur["invoice_no"], "receipt_status": pur.get("receipt_status"),
        "currency": inv_curr, "exchange_rate": inv_rate, "is_fx": is_fx,
        "grand_total_yer": grand_total, "grand_total_orig": grand_orig,
        "returned_yer": returned_yer, "returned_orig": returned_orig,
        "net_payable_yer": net_payable_yer, "net_payable_orig": net_payable_orig,
        "paid_yer": paid_yer, "paid_orig": paid_orig,
        "remaining_yer": remaining_yer, "remaining_orig": remaining_orig,
    }


def assert_purchase_payment_within_due(cur, purchase_id, pay_base_amt, exclude_payment_id=None, pay_orig_amt=None, pay_currency=None):
    """Blocks over-payment beyond the remaining unpaid balance (in foreign currency for FX invoices)."""
    summary = get_purchase_settlement_summary(cur, purchase_id, exclude_payment_id=exclude_payment_id)
    p_curr = clean_str(pay_currency or "").upper()
    if summary["is_fx"] and pay_orig_amt is not None and p_curr == summary["currency"]:
        pay_orig = to_dec(pay_orig_amt)
        if pay_orig > to_dec(summary["remaining_orig"] + DEC_4):
            raise ValueError(
                f"مبلغ السداد ({pay_orig} {p_curr}) يتجاوز الرصيد المتبقي على الفاتورة "
                f"{summary['invoice_no']} ({summary['remaining_orig']} {p_curr})"
            )
        return summary
    pay_dec = to_dec(pay_base_amt)
    if pay_dec > summary["remaining_yer"]:
        raise ValueError(
            f"مبلغ السداد ({pay_dec}) يتجاوز الرصيد المتبقي على الفاتورة {summary['invoice_no']} ({summary['remaining_yer']})"
        )
    return summary


def _resolve_fx_account(cur, is_loss, base_curr):
    if is_loss:
        cur.execute(
            "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
            "AND (account_category = 'Exchange_Loss' OR account_code = '506' OR account_name ILIKE '%%خسائر فروق%%') "
            "ORDER BY CASE WHEN account_category = 'Exchange_Loss' THEN 0 ELSE 1 END, account_code ASC LIMIT 1;"
        )
    else:
        cur.execute(
            "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
            "AND (account_category = 'Exchange_Gain' OR account_code = '402' OR account_name ILIKE '%%أرباح فروق%%') "
            "ORDER BY CASE WHEN account_category = 'Exchange_Gain' THEN 0 ELSE 1 END, account_code ASC LIMIT 1;"
        )
    row = cur.fetchone()
    if not row:
        raise ValueError("لم يتم العثور على حساب أرباح/خسائر فروق أسعار الصرف (402/506) في شجرة الحسابات")
    return resolve_leaf_account(cur, row["id"], base_curr)


def compute_purchase_fx_settlement(cur, linked_pur, pay_orig_amt, pay_curr, pay_base_amt, base_curr, summary):
    """Computes historical AP settlement amount and Realized FX Gain/Loss (IAS 21) for FX purchase payments."""
    result = {"ap_clear_base": to_dec(pay_base_amt), "fx_diff_base": DEC_0, "fx_acc": None, "fx_type": None}
    if not linked_pur or not summary or not summary.get("is_fx"):
        return result
    if clean_str(pay_curr).upper() != summary["currency"]:
        return result
    inv_rate = summary["exchange_rate"]
    pay_orig = to_dec(pay_orig_amt)
    is_final = abs(pay_orig - summary["remaining_orig"]) <= DEC_4
    ap_clear = summary["remaining_yer"] if is_final else to_dec(pay_orig * inv_rate)
    fx_diff = to_dec(to_dec(pay_base_amt) - ap_clear)
    if fx_diff == DEC_0:
        return result
    is_loss = fx_diff > DEC_0
    return {
        "ap_clear_base": ap_clear,
        "fx_diff_base": fx_diff,
        "fx_acc": _resolve_fx_account(cur, is_loss, base_curr),
        "fx_type": "FX_LOSS" if is_loss else "FX_GAIN",
    }


def sync_purchase_payment_status(cur, purchase_id):
    """Recomputes and updates purchases.payment_status (Unpaid -> Partial -> Paid) atomically."""
    if not purchase_id:
        return None
    summary = get_purchase_settlement_summary(cur, purchase_id)
    if summary.get("receipt_status") == "Cancelled":
        return "Cancelled"
    rem_chk = summary["remaining_orig"] if summary["is_fx"] else summary["remaining_yer"]
    net_chk = summary["net_payable_orig"] if summary["is_fx"] else summary["net_payable_yer"]
    paid_chk = summary["paid_orig"] if summary["is_fx"] else summary["paid_yer"]
    if net_chk == DEC_0 or rem_chk == DEC_0:
        new_status = "Paid"
    elif paid_chk > DEC_0:
        new_status = "Partial"
    else:
        new_status = "Unpaid"
    cur.execute("UPDATE public.purchases SET payment_status = %s WHERE id = %s;", (new_status, purchase_id))
    return new_status

def post_realized_fx_entry(cur, pay_id, pay_no, p_date, ap_acc, fx_info, base_curr, party_val, resolved_user):
    """Posts an automatic base-currency Realized FX Gain/Loss entry (IAS 21) linked to the payment."""
    fx_diff = fx_info.get("fx_diff_base", DEC_0)
    if fx_diff == DEC_0 or not fx_info.get("fx_acc"):
        return None
    fx_abs, is_loss = abs(fx_diff), fx_diff > DEC_0
    dr_acc = fx_info["fx_acc"] if is_loss else ap_acc
    cr_acc = ap_acc if is_loss else fx_info["fx_acc"]
    lbl = "خسائر" if is_loss else "أرباح"
    fx_jv_id, fx_jv_no = f"JV-FX-{pay_id}", f"AUTO-FX-{pay_no}"
    desc = f"{lbl} فروق عملة محققة - سند {pay_no} ({party_val or 'مورد'})"
    cur.execute(
        "INSERT INTO public.journal_entries "
        "(id, entry_no, entry_date, description, debit_account_id, credit_account_id, "
        "amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Payment', %s, %s, 1.000000, 'Posted', %s, %s);",
        (fx_jv_id, fx_jv_no, p_date, desc, dr_acc, cr_acc, fx_abs, fx_abs, fx_abs, pay_id, base_curr, desc, resolved_user),
    )
    insert_sorted_journal_lines(cur, fx_jv_id, [
        (dr_acc, f"مدين - {desc}", fx_abs, DEC_0, fx_abs, DEC_0),
        (cr_acc, f"دائن - {desc}", DEC_0, fx_abs, DEC_0, fx_abs),
    ])
    return fx_jv_no
