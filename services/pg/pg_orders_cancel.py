# services/pg/pg_orders_cancel.py
# IFRS-compliant order cancellation: reversals for journals, payments, stock & customer ledger (No Hard Delete)

from decimal import Decimal, ROUND_HALF_UP
from .db_pool import get_db_cursor, clean_str, to_decimal, generate_id
from .pg_inventory_tx_helper import record_inventory_tx
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .pg_audit import log_audit_event, get_active_user_context, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from services.security import assert_period_open

Q4 = Decimal("0.0001")
DELIVERED_STATES = {'تم التسليم', 'delivered', 'completed', 'مكتمل'}
CANCELLED_STATES = {'ملغى', 'ملغي', 'cancelled', 'canceled'}


def _reverse_order_journal(cur, orig_jv, actual_id, order_no, user_id):
    """ترحيل قيد عكسي متوازن لقيد الطلب/POS وتحديث حالة القيد الأصلي إلى Reversed"""
    if not orig_jv:
        return None
    status = str(orig_jv.get('status') or '').strip()
    if status == 'Reversed':
        return None
    orig_id = orig_jv['id']
    orig_no = clean_str(orig_jv.get('entry_no') or orig_id)
    if status != 'Posted':
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (orig_id, orig_no))
        cur.execute("DELETE FROM journal_entries WHERE id = %s;", (orig_id,))
        return None

    cur.execute("SELECT * FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (orig_id, orig_no))
    orig_lines = cur.fetchall()
    rev_no = f"REV-{orig_no}"
    desc = f"قيد عكسي لإلغاء الطلب {order_no}"
    if orig_lines:
        rev_id = generate_id("JV")
        curr = orig_jv.get('currency') or resolve_base_currency(cur)
        cur.execute("""
            INSERT INTO journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate,
                status, notes, created_by
            )
            VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, 'Order_Reversal', %s, %s, %s, 'Posted', %s, %s)
            ON CONFLICT (tenant_id, entry_no) DO NOTHING;
        """, (
            rev_id, rev_no, desc,
            orig_jv.get('credit_account_id'), orig_jv.get('debit_account_id'),
            to_decimal(orig_jv.get('amount')), to_decimal(orig_jv.get('total_amount')),
            to_decimal(orig_jv.get('base_amount')), actual_id,
            curr, to_decimal(orig_jv.get('exchange_rate') or 1),
            desc, user_id
        ))
        cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (rev_no,))
        rev_row = cur.fetchone()
        if rev_row:
            rev_lines = [
                (
                    ol.get('account_id'),
                    f"عكس - {ol.get('line_description') or order_no}",
                    to_decimal(ol.get('credit')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('debit')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('credit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
                    to_decimal(ol.get('debit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
                )
                for ol in orig_lines
            ]
            insert_sorted_journal_lines(cur, rev_row['id'], rev_lines)

    cur.execute(
        "UPDATE journal_entries SET status = 'Reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;",
        (f" | [ملغى بقيد عكسي {rev_no}]", orig_id)
    )
    return rev_no


def _assert_no_active_wip(cur, actual_id, order_no):
    """IAS 2 WIP Guard: حظر إلغاء الطلب عند وجود صرف خامات أو رصيد إنتاج تحت التشغيل نشط"""
    cur.execute("""
        SELECT id, production_order_no,
               COALESCE(wip_material_cost, 0) + COALESCE(wip_labor_cost, 0) + COALESCE(wip_overhead_cost, 0) AS total_wip,
               COALESCE(wip_cleared_amount, 0) AS cleared_wip
        FROM production_orders
        WHERE order_id = %s OR production_order_no IN (%s, 'PO-' || %s) OR id = %s;
    """, (actual_id, order_no, order_no, actual_id))
    po_rows = cur.fetchall() or []
    ref_candidates = {actual_id, order_no, f"PO-{order_no}"}
    for po in po_rows:
        if po.get('id'):
            ref_candidates.add(po['id'])
        if po.get('production_order_no'):
            ref_candidates.add(po['production_order_no'])
        if to_dec(po.get('total_wip')) > DEC_0 and to_dec(po.get('total_wip') - po.get('cleared_wip')) > DEC_0:
            raise ValueError("مخالفة حوكمة (IAS 2 WIP): للطلب رصيد إنتاج تحت التشغيل (WIP) نشط؛ يرجى تسوية أو إرجاع تكاليف التشغيل أولاً.")

    cur.execute("""
        SELECT COUNT(*) AS cnt FROM inventory_transactions
        WHERE reference_id = ANY(%s)
          AND transaction_type IN ('OUT_PRODUCTION', 'PRODUCTION_CONSUMPTION');
    """, (list(ref_candidates),))
    wip_cnt = int((cur.fetchone() or {}).get('cnt') or 0)
    if wip_cnt > 0:
        raise ValueError("مخالفة حوكمة (IAS 2 WIP): الطلب مرتبط بمواد خام مصروفة للمعمل (PRODUCTION_CONSUMPTION)؛ يرجى إرجاع المواد من أمر التشغيل أولاً.")


def cancel_order(payload):
    """إلغاء الطلب وفق معايير IFRS: قيد عكسي وحركة مخزون عكسية دون حذف مادي للسجلات"""
    data = payload.get('data') or payload
    oid = clean_str(data.get('id') or data.get('order_id') or data.get('order_no'))
    reason = clean_str(data.get('reason') or 'إلغاء الطلب')
    raw_uid = clean_str(data.get('user_id') or data.get('deleted_by') or get_active_user_context('admin'))
    if not oid:
        return {"deleted": False, "success": False, "error": "Missing order id"}

    with get_db_cursor(commit=True) as cur:
        cur.execute("""
            SELECT id, order_no, customer_id, order_date, status, total_amount, paid_amount, remaining_amount, exchange_rate
            FROM orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;
        """, (oid, oid))
        row = cur.fetchone()
        if not row:
            return {"deleted": False, "success": False, "status": "not_found", "id": oid}

        actual_id = row['id']
        order_no = clean_str(row.get('order_no') or actual_id)
        curr_status = clean_str(row.get('status') or '').lower()

        if curr_status in CANCELLED_STATES:
            return {"deleted": True, "cancelled": True, "already_cancelled": True, "id": actual_id, "order_no": order_no, "success": True}

        if curr_status in DELIVERED_STATES:
            raise ValueError("مخالفة حوكمة: لا يمكن إلغاء طلب تم تسليمه؛ يرجى تنفيذ عكس التسليم أولاً.")

        assert_period_open(cur, row.get('order_date'))
        u_id = resolve_active_user_id(cur, raw_uid)
        _assert_no_active_wip(cur, actual_id, order_no)

        cust_id = row.get('customer_id')
        tot_amt = to_decimal(row.get('total_amount'))
        paid_amt = to_decimal(row.get('paid_amount'))
        rem_amt = to_decimal(row.get('remaining_amount'))
        if rem_amt <= 0 and (tot_amt - paid_amt) > 0:
            rem_amt = tot_amt - paid_amt

        ord_rate = to_decimal(row.get('exchange_rate') or 1) or Decimal('1')
        rem_base = (rem_amt * ord_rate).quantize(Q4, rounding=ROUND_HALF_UP)
        if rem_base > 0 and cust_id and cust_id != 'CUST-GENERAL':
            cur.execute("UPDATE customers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (rem_base, cust_id))

        cur.execute("""
            SELECT inventory_id, warehouse_id, quantity, unit_cost
            FROM inventory_transactions
            WHERE reference_type = 'orders' AND reference_id = %s AND transaction_type != 'ORDER_CANCEL'
            ORDER BY inventory_id ASC, warehouse_id ASC;
        """, (actual_id,))
        for txn in cur.fetchall():
            inv_id = txn.get('inventory_id')
            wh_id = txn.get('warehouse_id') or 'WH-MAIN'
            qty = abs(to_decimal(txn.get('quantity')))
            u_cost = to_decimal(txn.get('unit_cost'))
            if inv_id and qty > 0:
                cur.execute("UPDATE inventory SET quantity = quantity + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (qty, inv_id))
                cur.execute("UPDATE warehouse_stock SET quantity = quantity + %s, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (qty, wh_id, inv_id))
                record_inventory_tx(
                    cur, inventory_id=inv_id, warehouse_id=wh_id, transaction_type='ORDER_CANCEL',
                    quantity=qty, unit_cost=u_cost, reference_type='orders', reference_id=actual_id,
                    notes=f"عكس صرف مخزون لإلغاء الطلب {order_no}",
                )

        cur.execute("""
            SELECT * FROM journal_entries
            WHERE ref_type IN ('Order', 'POSSale', 'POSCOGS', 'OrderDeposit', 'Receipt')
              AND ref_id IN (%s, %s)
            FOR UPDATE;
        """, (actual_id, order_no))
        reversed_jvs = []
        for jv in cur.fetchall():
            rev_no = _reverse_order_journal(cur, jv, actual_id, order_no, u_id)
            if rev_no:
                reversed_jvs.append(rev_no)

        cur.execute("UPDATE payments SET status = 'reversed', notes = COALESCE(notes, '') || %s WHERE order_id = %s AND LOWER(COALESCE(status, '')) != 'reversed';", (f" | [ملغى بحكم إلغاء الطلب {order_no}]", actual_id))
        cur.execute("UPDATE production_orders SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP WHERE order_id = %s;", (actual_id,))
        cur.execute("""
            UPDATE orders
            SET status = 'ملغى', payment_status = 'Cancelled', production_status = 'Cancelled',
                notes = COALESCE(notes, '') || %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        """, (f" | [ملغى: {reason}]", actual_id))

        if reversed_jvs:
            refresh_chart_balances_atomic(cur)

        log_audit_event(
            'orders', actual_id, 'CANCEL',
            old_values={'order_no': order_no, 'status': row.get('status'), 'total_amount': float(tot_amt)},
            new_values={'status': 'ملغى', 'reversed_journals': reversed_jvs, 'reason': reason},
            user_id=u_id, document_no=order_no, details=f"إلغاء الطلب {order_no} وفق حوكمة IFRS", cur=cur
        )

    return {"deleted": True, "cancelled": True, "id": actual_id, "order_no": order_no, "reversed_journals": reversed_jvs, "success": True}
