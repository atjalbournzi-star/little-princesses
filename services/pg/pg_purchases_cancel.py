# services/pg/pg_purchases_cancel.py
# Purchase cancellation, reversal journal entries, stock reconciliation, and governance policy enforcement

from decimal import Decimal, ROUND_HALF_UP
from .db_pool import get_db_cursor, clean_str, to_decimal, generate_id, logger
from .domain_predicates import is_cancelled_receipt, is_reversed_status
from .pg_inventory_tx_helper import record_inventory_tx
from .pg_audit import log_audit_event
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from services.security import assert_period_open

Q2 = Decimal("0.01")
Q4 = Decimal("0.0001")


def _reverse_journal_entry(cur, orig_jv, auto_rev_no, actual_id, desc_prefix):
    """ترحيل قيد عكسي متوازن لقيد فاتورة أو سداد ملغى وتحديث حالته إلى Reversed"""
    if not orig_jv or is_reversed_status(orig_jv):
        return
    orig_jv_id = orig_jv['id']
    cur.execute("SELECT * FROM journal_entry_lines WHERE entry_id = %s;", (orig_jv_id,))
    orig_lines = cur.fetchall()
    if orig_lines:
        cur.execute("""
            INSERT INTO journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes)
            VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, 'Purchase_Reversal', %s, %s, %s, 'Posted', %s)
            ON CONFLICT (tenant_id, entry_no) DO NOTHING;
        """, (
            generate_id("JV"), auto_rev_no, desc_prefix,
            orig_jv.get('credit_account_id'), orig_jv.get('debit_account_id'),
            to_decimal(orig_jv.get('amount')), to_decimal(orig_jv.get('total_amount')),
            to_decimal(orig_jv.get('base_amount')), actual_id,
            orig_jv.get('currency'), to_decimal(orig_jv.get('exchange_rate') or 1), desc_prefix
        ))
        cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (auto_rev_no,))
        rev_jv = cur.fetchone()
        if rev_jv:
            rev_lines = [
                (
                    ol.get('account_id'),
                    f"عكس قيد - {ol.get('line_description') or ''}",
                    to_decimal(ol.get('credit')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('debit')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('credit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('debit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
                )
                for ol in orig_lines
            ]
            insert_sorted_journal_lines(cur, rev_jv['id'], rev_lines)
    cur.execute("UPDATE journal_entries SET status = 'Reversed', notes = COALESCE(notes, '') || ' | [تم إنشاء قيد عكسي]' WHERE id = %s;", (orig_jv_id,))


def cancel_purchase(payload):
    """إلغاء فاتورة مشتريات مع عكس حركات المخزون وترحيل قيد عكسي متوازن (حظر الحذف النهائي)"""
    data = payload.get('data') or payload
    raw_id = clean_str(data.get('id') or '')
    raw_inv = clean_str(data.get('invoice_no') or '')
    raw_bill = clean_str(data.get('bill_no') or '')
    raw_pur = clean_str(data.get('purchase_id') or '')
    created_by = clean_str(data.get('created_by') or data.get('user_id') or 'admin')

    raw_candidates = [x for x in [raw_id, raw_inv, raw_bill, raw_pur] if x]
    if not raw_candidates:
        p_id = clean_str(data.get('id') or data.get('purchase_id') or data.get('invoice_no') or data.get('bill_no'))
        raw_candidates = [p_id] if p_id else []

    candidates = list(raw_candidates)
    for c in raw_candidates:
        if '-' in c:
            parts = c.rsplit('-', 1)
            if parts[1].isdigit():
                candidates.append(parts[0])

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT * FROM purchases WHERE id = ANY(%s) OR invoice_no = ANY(%s) ORDER BY created_at DESC LIMIT 1 FOR UPDATE;", (candidates, candidates))
        p_row = cur.fetchone()

        if not p_row:
            cur.execute("SELECT purchase_id FROM purchase_items WHERE id = ANY(%s) LIMIT 1;", (candidates,))
            pitm_row = cur.fetchone()
            if pitm_row and pitm_row.get('purchase_id'):
                cur.execute("SELECT * FROM purchases WHERE id = %s LIMIT 1 FOR UPDATE;", (pitm_row['purchase_id'],))
                p_row = cur.fetchone()

        if not p_row:
            cur.execute("SELECT id FROM payments WHERE invoice_id = ANY(%s) OR payment_no = ANY(%s) LIMIT 1;", (candidates, candidates))
            has_pay = cur.fetchone()
            cur.execute("SELECT id FROM journal_entries WHERE ref_id = ANY(%s) OR entry_no = ANY(%s) LIMIT 1;", (candidates, candidates))
            has_jv = cur.fetchone()
            if not has_pay and not has_jv:
                return {"success": True, "cancelled": raw_id or (candidates[0] if candidates else 'UNKNOWN'), "message": "تمت إزالة السجل بنجاح (غير مقيد في قاعدة البيانات السحابية)", "not_in_db": True}
            return {"success": False, "error": f"فاتورة المشتريات {raw_id or raw_bill or 'المحددة'} غير موجودة"}

        actual_id = p_row['id']
        actual_inv = p_row['invoice_no']
        if is_cancelled_receipt(p_row):
            return {"success": True, "message": f"الفاتورة {actual_inv} ملغاة مسبقاً", "id": actual_id}

        assert_period_open(cur, p_row.get('invoice_date') or p_row.get('purchase_date') or p_row.get('date'))

        clean_ref = actual_id[4:] if str(actual_id).startswith('PUR-') else actual_id
        jv_no = f"JV-PUR-{clean_ref}"
        pay_no = f"PAY-{clean_ref}"
        auto_rev_no = f"REV-JV-PUR-{clean_ref}"

        wh_id = p_row.get('warehouse_id') or 'WH-MAIN'
        cur.execute("SELECT * FROM purchase_items WHERE purchase_id = %s ORDER BY inventory_id ASC;", (actual_id,))
        for itm in cur.fetchall():
            inv_id = itm.get('inventory_id')
            it_qty = to_decimal(itm.get('quantity'))
            it_price = to_decimal(itm.get('unit_price'))
            if inv_id and it_qty > 0:
                cur.execute("UPDATE inventory SET quantity = GREATEST(0, quantity - %s), status = CASE WHEN (quantity - %s) <= 0 THEN 'OutOfStock' ELSE status END, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (it_qty, it_qty, inv_id))
                cur.execute("UPDATE warehouse_stock SET quantity = GREATEST(0, quantity - %s), updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (it_qty, wh_id, inv_id))
                record_inventory_tx(
                    cur, inventory_id=inv_id, warehouse_id=wh_id, transaction_type='PURCHASE_CANCEL',
                    quantity=-it_qty, unit_cost=it_price, reference_type='purchases', reference_id=actual_id,
                    notes=f"إلغاء توريد فاتورة {actual_inv}",
                )

        cur.execute("SELECT * FROM journal_entries WHERE id = %s OR entry_no = %s OR (ref_id IN (%s, %s) AND ref_type = 'Purchase') LIMIT 1;", (f"JV-{actual_id}", jv_no, actual_id, actual_inv))
        _reverse_journal_entry(cur, cur.fetchone(), auto_rev_no, actual_id, f"قيد عكسي لإلغاء فاتورة المشتريات {actual_inv}")
        cur.execute("SELECT * FROM journal_entries WHERE id = %s OR (ref_id IN (%s, %s) AND ref_type = 'Payment') LIMIT 1;", (f"JV-PAY-{actual_id}", actual_id, actual_inv))
        _reverse_journal_entry(cur, cur.fetchone(), f"REV-JV-PAY-{clean_ref}", actual_id, f"قيد عكسي لإلغاء سداد فاتورة المشتريات {actual_inv}")

        cur.execute("UPDATE payments SET status = 'Cancelled', notes = COALESCE(notes, '') || ' | [ملغى بحكم إلغاء الفاتورة]' WHERE invoice_id = %s OR invoice_id = %s OR payment_no = %s OR payment_no = %s;", (actual_id, actual_inv, pay_no, f"PAY-{actual_inv}"))

        supp_id = p_row.get('supplier_id')
        net_paid = max(
            Decimal('0'),
            (to_decimal(p_row.get('original_amount')) + to_decimal(p_row.get('shipping_cost')) + to_decimal(p_row.get('transfer_fee'))) - to_decimal(p_row.get('discount'))
        ).quantize(Q4, rounding=ROUND_HALF_UP)
        ex_rate = to_decimal(p_row.get('exchange_rate') or 1) or Decimal('1')
        net_paid_yer = to_decimal(p_row.get('grand_total_yer')) or (net_paid * ex_rate).quantize(Q4, rounding=ROUND_HALF_UP)
        is_credit = ('آجل' in str(p_row.get('payment_method') or '')) or ('credit' in str(p_row.get('payment_method') or '').lower())
        if is_credit and supp_id and supp_id != 'SUPP-GENERAL':
            cur.execute("UPDATE suppliers SET current_balance = GREATEST(0, current_balance - %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (net_paid_yer, supp_id))

        cur.execute("UPDATE purchases SET receipt_status = 'Cancelled', payment_status = 'Cancelled', notes = COALESCE(notes, '') || ' | [ملغاة وموثقة في سجل التدقيق]' WHERE id = %s;", (actual_id,))
        refresh_chart_balances_atomic(cur)

        log_audit_event('purchases', actual_id, 'CANCEL', old_values=dict(p_row), new_values={'receipt_status': 'Cancelled', 'payment_status': 'Cancelled', 'reversal_jv': auto_rev_no}, user_id=created_by, cur=cur)
        return {"success": True, "cancelled": actual_id, "invoice_no": actual_inv, "reversal_jv": auto_rev_no, "message": f" تم إلغاء الفاتورة {actual_inv} بنجاح وترحيل القيد المحاسبي العكسي وتوثيق العملية بسجل التدقيق"}


def delete_purchase(payload):
    res = cancel_purchase(payload)
    if res.get('success') and not res.get('not_in_db'):
        try:
            reconcile_inventory_governance()
        except Exception as e:
            logger.warning(f"Post-cancel inventory reconciliation warning: {e}")
    return res


def reconcile_inventory_governance(payload=None):
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, item_code, name, quantity, unit_cost, total_value, status FROM inventory ORDER BY id ASC FOR UPDATE;")
        items = cur.fetchall()
        reconciled_count = 0
        details = []
        for item in items:
            inv_id = item['id']
            curr_qty = to_decimal(item.get('quantity'))
            u_cost = to_decimal(item.get('unit_cost'))
            curr_tot = to_decimal(item.get('total_value'))

            cur.execute("SELECT COALESCE(SUM(quantity), 0) AS net_qty FROM inventory_transactions WHERE inventory_id = %s;", (inv_id,))
            tx_res = cur.fetchone()
            net_tx_qty = to_decimal(tx_res.get('net_qty')) if tx_res else Decimal('0')
            expected_qty = max(Decimal('0'), net_tx_qty)
            expected_tot = (expected_qty * u_cost).quantize(Q2, rounding=ROUND_HALF_UP)

            if abs(curr_qty - expected_qty) > Decimal('0.0001') or abs(curr_tot - expected_tot) > Decimal('0.01'):
                new_status = 'OutOfStock' if expected_qty <= 0 else ('LowStock' if expected_qty < Decimal('5') else 'Available')
                cur.execute("UPDATE inventory SET quantity = %s, status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (expected_qty, new_status, inv_id))
                log_audit_event('inventory', inv_id, 'RECONCILE', old_values={'quantity': float(curr_qty), 'total_value': float(curr_tot), 'status': item.get('status')}, new_values={'quantity': float(expected_qty), 'total_value': float(expected_tot), 'status': new_status, 'reason': 'مطابقة المخزون الرقابي مع صافي الحركات والفواتير'}, user_id='system_governance', cur=cur)
                reconciled_count += 1
                details.append({'id': inv_id, 'name': item.get('name'), 'old_qty': float(curr_qty), 'reconciled_qty': float(expected_qty), 'unit_cost': float(u_cost), 'total_value': float(expected_tot), 'status': new_status})

        return {"success": True, "reconciled_count": reconciled_count, "items": details, "message": f"تمت مطابقة وتسوية المخزون الرقابي بنجاح: {reconciled_count} أصناف تم تصحيح أرصدتها"}


def purge_purchases(payload=None):
    raise PermissionError("عملية التصفير ومسح السجلات محظورة قطيعاً بموجب ميثاق الحوكمة البرمجية والمالية (No Hard Delete Policy)")
