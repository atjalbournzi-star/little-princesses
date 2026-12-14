# services/pg/pg_factory_delivery.py
# Order delivery, multi-currency final settlement, COGS clearance, and IFRS delivery reversal (<= 220 lines)

from decimal import Decimal
import logging
from .db_pool import get_db_cursor, clean_str, generate_id
from .domain_predicates import has_registered_customer
from .account_resolver import (
    resolve_account_id, resolve_receiving_account, resolve_customer_advance_account,
    resolve_receivables_account, resolve_sales_revenue_account, resolve_leaf_account,
)
from .pg_factory_commission_approve import auto_credit_all_stages_commissions
from .pg_delivery_cogs import record_delivery_cogs, reverse_delivery_cogs
from .pg_accounts import refresh_chart_balances_atomic
from .pg_sequences import get_next_sequence_number
from .journal_lines_helper import post_journal_entry_atomic
from .pg_tailoring_engine import close_cmt_custody_on_delivery
from .pg_marketing_bridge import notify_marketing_attribution_async
from .pg_ifrs_reversal import reverse_journals_by_ref
from .pg_credit_guard import assert_customer_credit_limit
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_FactoryDelivery")


def _is_delivered_state(st, pst):
    s, p = str(st or '').lower(), str(pst or '').lower()
    return any(k in s for k in ('delivered', 'مسلم', 'تم التسليم', 'completed')) or any(k in p for k in ('delivered', 'مسلم', 'تم التسليم'))


def _fetch_order_for_delivery(cur, order_id):
    cands = [order_id] if order_id.startswith("ORD-") else [order_id, f"ORD-{order_id}"]
    cur.execute("SELECT * FROM orders WHERE id = ANY(%s) LIMIT 1 FOR UPDATE;", (cands,))
    order = cur.fetchone()
    if not order:
        cur.execute("SELECT * FROM orders WHERE order_no = ANY(%s) LIMIT 1 FOR UPDATE;", (cands,))
        order = cur.fetchone()
    if not order:
        cur.execute("SELECT order_id FROM production_orders WHERE id = %s OR production_order_no = %s LIMIT 1;", (order_id, order_id))
        po_link = cur.fetchone()
        if po_link and po_link.get('order_id'):
            cur.execute("SELECT * FROM orders WHERE id = %s LIMIT 1 FOR UPDATE;", (po_link['order_id'],))
            order = cur.fetchone()
    return order


def _compute_fx_delivery_amounts(order, base_curr, new_total, old_paid, collected_amt, discount_amt, new_remaining):
    ord_curr = clean_str(order.get('currency') or base_curr)
    ord_rate = to_dec(order.get('exchange_rate') or Decimal('1'), DEC_6)
    if ord_curr == base_curr or ord_rate <= DEC_0:
        return ord_curr, Decimal('1.000000'), new_total, old_paid, collected_amt, discount_amt, new_remaining
    b_tot, b_old = to_dec(new_total * ord_rate), to_dec(old_paid * ord_rate)
    b_col, b_disc = to_dec(collected_amt * ord_rate), to_dec(discount_amt * ord_rate)
    if new_remaining > DEC_0:
        b_rem = to_dec(b_tot - b_old - b_col)
    else:
        b_rem = DEC_0
        if collected_amt > DEC_0:
            b_col = to_dec(b_tot - b_old)
        elif old_paid > DEC_0:
            b_old = b_tot
    return ord_curr, ord_rate, b_tot, b_old, b_col, b_disc, b_rem


def deliver_and_settle_order(payload):
    data = payload.get('data') or payload
    order_id = clean_str(data.get('order_id') or data.get('id') or data.get('order_no'))
    if not order_id:
        return {"success": False, "error": "رقم الطلب مطلوب للتسليم والتحصيل"}
    raw_col = data.get('amount_collected') if data.get('amount_collected') is not None else data.get('amount')
    collected_amt, discount_amt = to_dec(raw_col), to_dec(data.get('discount') or 0)
    if collected_amt < DEC_0 or discount_amt < DEC_0:
        return {"success": False, "error": "لا يمكن أن تكون قيمة التحصيل أو الخصم سالبة"}
    account_id = clean_str(data.get('account_id') or '')
    payment_method = clean_str(data.get('payment_method') or 'نقد (كاش)')
    delivery_notes = clean_str(data.get('notes') or 'تسليم الفستان واستلام المتبقي')

    try:
        with get_db_cursor(commit=True) as cur:
            assert_period_open(cur, None)
            order = _fetch_order_for_delivery(cur, order_id)
            if not order:
                return {"success": False, "error": f"الطلب [{order_id}] غير موجود"}
            real_order_id, order_no = order['id'], order.get('order_no') or order['id']
            if _is_delivered_state(order.get('status'), order.get('production_status')):
                return {"success": False, "error": f"الطلب [{order_no}] تم تسليمه مسبقاً ولا يمكن تكرار التسليم"}
            cur.execute("SELECT stage, status FROM production_orders WHERE order_id = %s OR production_order_no = %s OR id = %s LIMIT 1 FOR UPDATE;", (real_order_id, f"PO-{order_no}", real_order_id))
            po_chk = cur.fetchone()
            if po_chk and ('deliver' in str(po_chk.get('status') or '').lower() or 'تم التسليم' in str(po_chk.get('stage') or '')):
                return {"success": False, "error": f"الطلب [{order_no}] تم تسليمه مسبقاً ولا يمكن تكرار التسليم"}

            cust_id, cust_name, child_name = order.get('customer_id'), '', ''
            if cust_id:
                cur.execute("SELECT name FROM customers WHERE id = %s LIMIT 1;", (cust_id,))
                cust_name = (cur.fetchone() or {}).get('name', '')
            if order.get('child_id'):
                cur.execute("SELECT child_name FROM children WHERE id = %s LIMIT 1;", (order['child_id'],))
                child_name = (cur.fetchone() or {}).get('child_name', '')

            tot_amount, old_paid = to_dec(order.get('total_amount') or 0), to_dec(order.get('paid_amount') or 0)
            del_fee, del_mode = to_dec(order.get('delivery_fee') or 0), clean_str(order.get('delivery_payment_mode') or 'DIRECT_TO_COURIER')
            cur_rem = to_dec(order.get('remaining_amount') if order.get('remaining_amount') is not None else max(DEC_0, tot_amount - old_paid))
            if cur_rem <= DEC_0 and (tot_amount - old_paid) > DEC_0:
                cur_rem = to_dec(tot_amount - old_paid)
            if collected_amt <= DEC_0 and cur_rem > DEC_0 and 'amount_collected' not in data and 'amount' not in data:
                collected_amt = max(DEC_0, to_dec(cur_rem - discount_amt))
            if discount_amt > tot_amount:
                return {"success": False, "error": "قيمة الخصم لا يمكن أن تتجاوز إجمالي الطلب"}
            new_total = to_dec(tot_amount - discount_amt) if discount_amt > DEC_0 else tot_amount
            allowed_rem = max(DEC_0, to_dec(new_total - old_paid))
            if to_dec(old_paid + collected_amt) > new_total:
                return {"success": False, "error": f"المبلغ المحصّل ({collected_amt}) يتجاوز الرصيد المتبقي على الطلب ({allowed_rem})"}
            new_paid, new_remaining = to_dec(old_paid + collected_amt), max(DEC_0, to_dec(new_total - (old_paid + collected_amt)))
            new_pay_status = 'Paid' if new_remaining <= DEC_0 else ('Partial' if new_paid > DEC_0 else 'Unpaid')

            cur.execute("UPDATE orders SET status = 'delivered', production_status = 'Delivered', total_amount = %s, paid_amount = %s, payment_status = %s, delivery_date = CURRENT_DATE, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_total, new_paid, new_pay_status, real_order_id))
            if new_remaining <= DEC_0:
                cur.execute("UPDATE order_items SET paid_amount = total_amount, remaining_amount = 0.0 WHERE order_id = %s;", (real_order_id,))
            cur.execute("UPDATE production_orders SET stage = 'تم التسليم', progress = 100, status = 'Completed', updated_at = CURRENT_TIMESTAMP WHERE order_id = %s OR production_order_no = %s OR id = %s OR production_order_no = 'PO-' || %s;", (real_order_id, f"PO-{order_no}", real_order_id, order_no))

            base_curr = resolve_base_currency(cur)
            ord_curr, ord_rate, base_new_total, base_old_paid, base_collected, base_discount, base_remaining = _compute_fx_delivery_amounts(
                order, base_curr, new_total, old_paid, collected_amt, discount_amt, new_remaining
            )
            if cust_id and cust_id != 'CUST-GENERAL':
                if base_collected > DEC_0 or base_discount > DEC_0:
                    cur.execute("UPDATE customers SET current_balance = COALESCE(current_balance, 0.0) - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (to_dec(base_collected + base_discount), cust_id))
                if base_remaining > DEC_0:
                    assert_customer_credit_limit(cur, cust_id, base_remaining, existing_credit_base=base_remaining, check_current_balance=True)
                cur.execute("UPDATE customers SET category = 'دائم', updated_at = CURRENT_TIMESTAMP WHERE id = %s AND COALESCE(category, 'جديد') = 'جديد' AND (SELECT COUNT(*) FROM orders WHERE customer_id = %s AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'ملغي', 'ملغى', 'returned')) >= 2;", (cust_id, cust_id))

            auto_credit_all_stages_commissions(cur, real_order_id, order_no, child_name)
            pay_id, jv_id = None, None
            raw_target = resolve_account_id(cur, account_id, resolve_receiving_account(cur, payment_method, ord_curr), currency=ord_curr)
            target_treasury_acc = resolve_leaf_account(cur, raw_target, ord_curr)
            revenue_acc = resolve_leaf_account(cur, resolve_sales_revenue_account(cur), base_curr)
            advance_acc = resolve_leaf_account(cur, resolve_customer_advance_account(cur), base_curr)
            ar_acc = resolve_leaf_account(cur, resolve_receivables_account(cur), base_curr)

            if collected_amt > DEC_0:
                pay_id = get_next_sequence_number(cur, 'RV', fallback_prefix='RV-')
                p_notes = f"سند قبض تسليم نهائي لطلب {order_no} ({cust_name or 'العميل'}) | {delivery_notes}"
                cur.execute("INSERT INTO payments (id, payment_no, order_id, customer_id, payment_type, amount, currency, exchange_rate, base_amount, payment_method, reference_no, account_id, date, status, notes, party_name, target_account_id) VALUES (%s, %s, %s, %s, 'Receipt', %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, 'Confirmed', %s, %s, %s);",
                            (pay_id, pay_id, real_order_id, cust_id, collected_amt, ord_curr, ord_rate, base_collected, payment_method, order_no, target_treasury_acc, p_notes, cust_name or 'العميل', revenue_acc))

            if new_total > DEC_0:
                jv_no, jv_id = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-'), f"JV-DELIV-{order_no}"
                cur.execute("SELECT 1 FROM journal_entries WHERE id = %s LIMIT 1;", (jv_id,))
                if cur.fetchone():
                    jv_id = generate_id("JV")
                j_desc = f"إثبات إيراد وتسليم طلب {order_no} ({cust_name or 'العميل'})"
                dr_head = target_treasury_acc if collected_amt > DEC_0 else (ar_acc if new_remaining > DEC_0 else advance_acc)
                deliv_lines = []
                if old_paid > DEC_0:
                    deliv_lines.append((advance_acc, f"مدين - تسوية أمانات وعربون مسدد مسبقاً {order_no}", old_paid, DEC_0, base_old_paid, DEC_0))
                if collected_amt > DEC_0:
                    deliv_lines.append((target_treasury_acc, f"مدين - نقد محصل عند تسليم طلب {order_no}", collected_amt, DEC_0, base_collected, DEC_0))
                if new_remaining > DEC_0:
                    deliv_lines.append((ar_acc, f"مدين - رصيد آجل متبقي على العميل {cust_name} ({order_no})", new_remaining, DEC_0, base_remaining, DEC_0))
                deliv_lines.append((revenue_acc, f"دائن - إيراد تفصيل فستان {order_no} ({cust_name})", DEC_0, new_total, DEC_0, base_new_total))
                post_journal_entry_atomic(cur, entry_id=jv_id, entry_no=jv_no, description=j_desc, debit_account_id=dr_head, credit_account_id=revenue_acc, amount=new_total, base_amount=base_new_total, ref_type='SalesDelivery', ref_id=real_order_id, currency=ord_curr, exchange_rate=ord_rate, notes=j_desc, lines=deliv_lines)

            close_cmt_custody_on_delivery(cur, real_order_id, data.get('leftover_returned_qty'), cust_name)
            record_delivery_cogs(cur, real_order_id, order_no, cust_name, child_name)
            refresh_chart_balances_atomic(cur)
            camp_id = clean_str(order.get('campaign_id'))

        if camp_id:
            notify_marketing_attribution_async(real_order_id, order_no, camp_id, float(new_total), ord_curr, float(base_new_total), 'order_delivered', cust_id)
        amt_fmt = f"{float(collected_amt):,.2f}".replace('.00', '')
        child_part = f" للأميرة [{child_name}]" if child_name else ""
        return {
            "success": True,
            "message": f"مبروك! تم تسليم الطلب [{order_no}]{child_part} للعميل [{cust_name or 'الكريمة'}] بنجاح وتحصيل {amt_fmt} {ord_curr}",
            "data": {"order_id": real_order_id, "order_no": order_no, "customer_name": cust_name, "child_name": child_name, "total_amount": float(new_total), "paid_amount": float(new_paid), "remaining_amount": float(new_remaining), "amount_collected": float(collected_amt), "delivery_fee": float(del_fee), "delivery_payment_mode": del_mode, "payment_id": pay_id, "journal_entry_id": jv_id, "status": "تم التسليم"},
        }
    except Exception as err:
        logger.error(f"Error in deliver_and_settle_order for {order_id}: {err}", exc_info=True)
        return {"success": False, "error": f"فشل عملية التسليم والترحيل المالي: {str(err)}"}


def reverse_order_delivery(payload):
    """عكس تسليم الطلب (نقدياً أو آجلاً بصفر نقد) مع عكس SalesDelivery وProductionCOGS ضمن حارس Migration 010"""
    data = payload.get('data') or payload
    order_id = clean_str(data.get('order_id') or data.get('id') or data.get('order_no'))
    if not order_id:
        return {"success": False, "error": "رقم الطلب مطلوب لإلغاء التسليم"}

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, None)
        cur.execute("SELECT * FROM orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;", (order_id, order_id))
        order = cur.fetchone()
        if not order:
            return {"success": False, "error": "الطلب غير موجود"}
        real_order_id, order_no = order['id'], order.get('order_no') or order['id']
        cur.execute("SET LOCAL app.allow_order_transition = 'on';")
        cur.execute("SELECT id, amount, COALESCE(base_amount, amount) AS base_amount FROM payments WHERE order_id = %s AND COALESCE(status, '') != 'Cancelled' AND payment_type IN ('Receipt', 'Final_Receipt', 'Final_Settlement') AND notes ILIKE '%%تسليم نهائي%%' ORDER BY created_at DESC LIMIT 1 FOR UPDATE;", (real_order_id,))
        p_row = cur.fetchone()
        p_amt, p_base = (to_dec(p_row['amount']), to_dec(p_row.get('base_amount') or p_row['amount'])) if p_row else (DEC_0, DEC_0)

        if p_row:
            cur.execute("UPDATE payments SET status = 'Cancelled', notes = COALESCE(notes, '') || ' | [ملغى بالتراجع عن التسليم]' WHERE order_id = %s AND COALESCE(status, '') != 'Cancelled' AND payment_type IN ('Receipt', 'Final_Receipt', 'Final_Settlement') AND notes ILIKE '%%تسليم نهائي%%';", (real_order_id,))
            if has_registered_customer(order) and p_base > DEC_0:
                cur.execute("UPDATE customers SET current_balance = COALESCE(current_balance, 0.0) + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (p_base, order['customer_id']))

        rev_sales = reverse_journals_by_ref(cur, real_order_id, ref_type='SalesDelivery', rev_ref_type='SalesDelivery_Reversal', desc_prefix=f"عكس قيد تسليم الطلب {order_no}")
        rev_cogs = reverse_delivery_cogs(cur, real_order_id, order_no)
        new_paid = max(DEC_0, to_dec(to_dec(order.get('paid_amount') or 0) - p_amt))
        cur.execute("UPDATE orders SET status = 'جاهز للتسليم', production_status = 'Ready', paid_amount = %s, payment_status = %s, delivery_date = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_paid, 'Partial' if new_paid > DEC_0 else 'Unpaid', real_order_id))
        if p_amt > DEC_0:
            cur.execute("UPDATE order_items SET paid_amount = GREATEST(0.0, COALESCE(paid_amount, 0.0) - %s), remaining_amount = LEAST(total_amount, COALESCE(remaining_amount, 0.0) + %s) WHERE order_id = %s;", (p_amt, p_amt, real_order_id))
        cur.execute("UPDATE production_orders SET stage = 'جاهز للتسليم', progress = 95, status = 'In Progress', updated_at = CURRENT_TIMESTAMP WHERE order_id = %s OR production_order_no = %s OR production_order_no = 'PO-' || %s;", (real_order_id, f"PO-{order_no}", order_no))
        refresh_chart_balances_atomic(cur)

    return {"success": True, "order_id": real_order_id, "order_no": order_no, "reversed_sales": [r for r in (rev_sales or []) if r], "reversed_cogs": rev_cogs, "message": f"تم إلغاء تسليم الطلب {order_no} وإعادته إلى قائمة الطلبات الجاهزة"}
