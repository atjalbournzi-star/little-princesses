import logging
from .db_pool import get_db_cursor, clean_num, clean_str, generate_id, today_str
from .account_resolver import (
    resolve_account_id, resolve_receiving_account,
    resolve_customer_advance_account, resolve_receivables_account,
    resolve_sales_revenue_account, resolve_leaf_account
)
from .pg_factory_commission_approve import auto_credit_all_stages_commissions
from .pg_delivery_cogs import record_delivery_cogs, reverse_delivery_cogs, cascade_account_balances
from .pg_accounts import refresh_chart_balances_atomic
from .pg_sequences import get_next_sequence_number
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_tailoring_engine import close_cmt_custody_on_delivery
from .pg_marketing_bridge import notify_marketing_attribution_async
from services.security import assert_period_open
from .decimal_math import resolve_base_currency

logger = logging.getLogger("LittlePrincesses_PG_FactoryDelivery")


def deliver_and_settle_order(payload):
    data = payload.get('data') or payload
    order_id = clean_str(data.get('order_id') or data.get('id') or data.get('order_no'))
    if not order_id: return {"success": False, "error": "رقم الطلب مطلوب للتسليم والتحصيل"}
    collected_amt = clean_num(data.get('amount_collected') if data.get('amount_collected') is not None else data.get('amount'))
    discount_amt = clean_num(data.get('discount') or 0.0)
    if collected_amt < 0 or discount_amt < 0: return {"success": False, "error": "لا يمكن أن تكون قيمة التحصيل أو الخصم سالبة"}
    account_id = clean_str(data.get('account_id') or '')
    payment_method = clean_str(data.get('payment_method') or 'نقد (كاش)')
    delivery_notes = clean_str(data.get('notes') or 'تسليم الفستان واستلام المتبقي')

    try:
        with get_db_cursor(commit=True) as cur:
            assert_period_open(cur, None)
            # 1. Fetch & lock order
            cur.execute("SELECT * FROM orders WHERE id = %s OR order_no = %s OR id = 'ORD-' || %s LIMIT 1 FOR UPDATE;", (order_id, order_id, order_id))
            order = cur.fetchone()
            if not order:
                cur.execute("SELECT order_id FROM production_orders WHERE id = %s OR production_order_no = %s LIMIT 1;", (order_id, order_id))
                po_link = cur.fetchone()
                if po_link and po_link.get('order_id'):
                    cur.execute("SELECT * FROM orders WHERE id = %s LIMIT 1 FOR UPDATE;", (po_link['order_id'],))
                    order = cur.fetchone()
            if not order:
                return {"success": False, "error": f"الطلب [{order_id}] غير موجود"}

            real_order_id = order['id']
            order_no = order.get('order_no') or real_order_id
            st, pst = str(order.get('status') or '').lower(), str(order.get('production_status') or '').lower()
            if 'delivered' in st or 'مسلم' in st or 'delivered' in pst or 'مسلم' in pst or 'completed' in st:
                return {"success": False, "error": f"الطلب [{order_no}] تم تسليمه مسبقاً ولا يمكن تكرار التسليم"}

            cur.execute("SELECT id, stage, status FROM production_orders WHERE order_id = %s OR production_order_no = %s OR id = %s LIMIT 1;", (real_order_id, f"PO-{order_no}", real_order_id))
            po_chk = cur.fetchone()
            if po_chk:
                po_st, po_sg = str(po_chk.get('status') or '').lower(), str(po_chk.get('stage') or '')
                if 'deliver' in po_st or 'مسلم' in po_st or 'تم التسليم' in po_sg:
                    return {"success": False, "error": f"الطلب [{order_no}] تم تسليمه مسبقاً ولا يمكن تكرار التسليم"}

            cust_id = order.get('customer_id')
            cust_name = ''
            if cust_id:
                cur.execute("SELECT name FROM customers WHERE id = %s LIMIT 1;", (cust_id,))
                c_row = cur.fetchone()
                if c_row: cust_name = c_row['name']
            child_name = ''
            if order.get('child_id'):
                cur.execute("SELECT child_name FROM children WHERE id = %s LIMIT 1;", (order['child_id'],))
                ch_row = cur.fetchone()
                if ch_row: child_name = ch_row['child_name']

            tot_amount = clean_num(order.get('total_amount') or 0.0)
            old_paid = clean_num(order.get('paid_amount') or 0.0)
            del_fee = clean_num(order.get('delivery_fee') or 0.0)
            del_mode = clean_str(order.get('delivery_payment_mode') or 'DIRECT_TO_COURIER')
            cur_remaining = clean_num(order.get('remaining_amount') or max(0.0, tot_amount - old_paid))

            if collected_amt <= 0 and cur_remaining > 0 and 'amount_collected' not in data:
                collected_amt = max(0.0, cur_remaining - discount_amt)

            if discount_amt > tot_amount:
                return {"success": False, "error": "قيمة الخصم لا يمكن أن تتجاوز إجمالي الطلب"}
            new_total = tot_amount - discount_amt if discount_amt > 0 else tot_amount
            new_paid = min(new_total, old_paid + collected_amt)
            new_remaining = max(0.0, new_total - new_paid)
            new_pay_status = 'Paid' if new_remaining <= 0 else ('Partial' if new_paid > 0 else 'Unpaid')

            # 2. Update order & items status to delivered
            cur.execute("""
                UPDATE orders SET status = 'delivered', production_status = 'Delivered',
                    total_amount = %s, paid_amount = %s, payment_status = %s,
                    delivery_date = CURRENT_DATE, updated_at = CURRENT_TIMESTAMP WHERE id = %s;
            """, (new_total, new_paid, new_pay_status, real_order_id))

            cur.execute("UPDATE order_items SET paid_amount = total_amount, remaining_amount = 0.0 WHERE order_id = %s;", (real_order_id,))
            cur.execute("""
                UPDATE production_orders SET stage = 'تم التسليم ✅', progress = 100, status = 'Completed', updated_at = CURRENT_TIMESTAMP
                WHERE order_id = %s OR production_order_no = %s OR id = %s OR production_order_no = 'PO-' || %s;
            """, (real_order_id, f"PO-{order_no}", real_order_id, order_no))

            if cust_id and (collected_amt > 0 or discount_amt > 0):
                cur.execute("UPDATE customers SET current_balance = GREATEST(0.0, COALESCE(current_balance, 0.0) - %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (round((collected_amt + discount_amt) * (clean_num(order.get('exchange_rate') or 1.0) or 1.0), 4), cust_id))

            auto_credit_all_stages_commissions(cur, real_order_id, order_no, child_name)

            # 4. Atomic Double-Entry Financial Settlement at Delivery
            pay_id, jv_id, base_curr = None, None, resolve_base_currency(cur)
            raw_target = resolve_account_id(cur, account_id, resolve_receiving_account(cur, payment_method, base_curr), currency=base_curr)
            target_treasury_acc = resolve_leaf_account(cur, raw_target, base_curr)
            revenue_acc = resolve_leaf_account(cur, resolve_sales_revenue_account(cur), base_curr)
            advance_acc = resolve_leaf_account(cur, resolve_customer_advance_account(cur), base_curr)
            ar_acc = resolve_leaf_account(cur, resolve_receivables_account(cur), base_curr)

            if collected_amt > 0:
                pay_no = get_next_sequence_number(cur, 'RV', fallback_prefix='RV-')
                pay_id = pay_no
                p_notes = f"سند قبض تسليم نهائي لطلب {order_no} ({cust_name or 'العميل'}) | {delivery_notes}"
                cur.execute("""
                    INSERT INTO payments (id, payment_no, order_id, customer_id, payment_type, amount, currency,
                        exchange_rate, base_amount, payment_method, reference_no, account_id, date, status, notes, party_name, target_account_id)
                    VALUES (%s, %s, %s, %s, 'Receipt', %s, 'YER', 1.0, %s, %s, %s, %s, CURRENT_DATE, 'Confirmed', %s, %s, %s);
                """, (pay_id, pay_no, real_order_id, cust_id, collected_amt, collected_amt, payment_method, order_no, target_treasury_acc, p_notes, cust_name or 'العميل', revenue_acc))

            if new_total > 0:
                jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
                jv_id = f"JV-DELIV-{order_no}"
                j_desc = f"إثبات إيراد وتسليم طلب {order_no} ({cust_name or 'العميل'})"
                cur.execute("""
                    INSERT INTO journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                        amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes)
                    VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, 'SalesDelivery', %s, 'YER', 1.0, 'Posted', %s)
                    ON CONFLICT (entry_no) DO UPDATE SET amount = EXCLUDED.amount;
                """, (jv_id, jv_no, j_desc, target_treasury_acc, revenue_acc, new_total, new_total, new_total, real_order_id, j_desc))
                cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (jv_no,))
                act_jv_id = cur.fetchone()['id']
                cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (act_jv_id,))

                deliv_lines = []
                if old_paid > 0:
                    deliv_lines.append((advance_acc, f"مدين - تسوية أمانات وعربون مسدد مسبقاً {order_no}", old_paid, 0.0, old_paid, 0.0))
                if collected_amt > 0:
                    deliv_lines.append((target_treasury_acc, f"مدين - نقد محصل عند تسليم طلب {order_no}", collected_amt, 0.0, collected_amt, 0.0))
                if new_remaining > 0:
                    deliv_lines.append((ar_acc, f"مدين - رصيد آجل متبقي على العميل {cust_name} ({order_no})", new_remaining, 0.0, new_remaining, 0.0))
                deliv_lines.append((revenue_acc, f"دائن - إيراد تفصيل فستان {order_no} ({cust_name})", 0.0, new_total, 0.0, new_total))
                insert_sorted_journal_lines(cur, act_jv_id, deliv_lines)

            # 5. COGS Recognition, CMT Custody Closure & Rollup Cascade
            close_cmt_custody_on_delivery(cur, real_order_id, data.get('leftover_returned_qty'), cust_name)
            cogs_data = record_delivery_cogs(cur, real_order_id, order_no, cust_name, child_name)
            refresh_chart_balances_atomic(cur)
            camp_id = clean_str(order.get('campaign_id'))
            ord_curr = clean_str(order.get('currency') or 'YER')

        if camp_id:
            notify_marketing_attribution_async(real_order_id, order_no, camp_id, new_total, ord_curr, new_total, 'order_delivered', cust_id)

        congrats = f"👑 مبروك! تم تسليم فستان الأميرة [{child_name or 'الجميلة'}] للعميل [{cust_name or 'الكريمة'}] بنجاح، وتحصيل {collected_amt} ر.ي وإثبات سند القبض وإيراد المبيعات ✨"
        return {
            "success": True, "message": congrats,
            "data": {
                "order_id": real_order_id, "order_no": order_no, "customer_name": cust_name,
                "child_name": child_name, "total_amount": new_total, "paid_amount": new_paid,
                "remaining_amount": new_remaining, "amount_collected": collected_amt,
                "delivery_fee": del_fee, "delivery_payment_mode": del_mode,
                "payment_id": pay_id, "journal_entry_id": jv_id, "status": "تم التسليم ✅"
            }
        }
    except Exception as err:
        logger.error(f"Error in deliver_and_settle_order for {order_id}: {err}", exc_info=True)
        return {"success": False, "error": f"فشل عملية التسليم والترحيل المالي: {str(err)}"}


def reverse_order_delivery(payload):
    data = payload.get('data') or payload
    order_id = clean_str(data.get('order_id') or data.get('id') or data.get('order_no'))
    if not order_id:
        return {"success": False, "error": "رقم الطلب مطلوب لإلغاء التسليم"}

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT * FROM orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;", (order_id, order_id))
        order = cur.fetchone()
        if not order:
            return {"success": False, "error": "الطلب غير موجود"}

        real_order_id = order['id']
        order_no = order.get('order_no') or real_order_id

        cur.execute("SELECT amount, COALESCE(base_amount, amount) AS base_amount, account_id FROM payments WHERE order_id = %s AND COALESCE(status, '') != 'Cancelled' AND payment_type IN ('Receipt', 'Final_Receipt', 'Final_Settlement') AND notes ILIKE '%%تسليم نهائي%%' ORDER BY created_at DESC LIMIT 1;", (real_order_id,))
        p_row = cur.fetchone()
        if p_row:
            from .pg_ifrs_reversal import reverse_journals_by_ref
            p_amt = clean_num(p_row['amount'])
            cur.execute("UPDATE payments SET status = 'Cancelled', notes = COALESCE(notes, '') || ' | [ملغى بالتراجع عن التسليم]' WHERE order_id = %s AND COALESCE(status, '') != 'Cancelled' AND payment_type IN ('Receipt', 'Final_Receipt', 'Final_Settlement') AND notes ILIKE '%%تسليم نهائي%%';", (real_order_id,))
            reverse_journals_by_ref(cur, real_order_id, ref_type='SalesDelivery', rev_ref_type='SalesDelivery_Reversal', desc_prefix=f"عكس قيد تسليم الطلب {order_no}")
            reverse_delivery_cogs(cur, real_order_id, order_no); refresh_chart_balances_atomic(cur)

            cur.execute("""
                UPDATE orders SET status = 'جاهز للتسليم 🛍️', production_status = 'Ready',
                    paid_amount = GREATEST(0.0, paid_amount - %s),
                    payment_status = CASE WHEN (paid_amount - %s) > 0 THEN 'Partial' ELSE 'Unpaid' END, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
            """, (p_amt, p_amt, real_order_id))

            cur.execute("""
                UPDATE order_items SET paid_amount = GREATEST(0.0, paid_amount - %s),
                    remaining_amount = LEAST(total_amount, remaining_amount + %s)
                WHERE order_id = %s;
            """, (p_amt, p_amt, real_order_id))

            if order.get('customer_id'):
                cur.execute("UPDATE customers SET current_balance = current_balance + %s WHERE id = %s;", (clean_num(p_row.get('base_amount') or p_amt), order['customer_id']))
        else:
            cur.execute("UPDATE orders SET status = 'جاهز للتسليم 🛍️', production_status = 'Ready', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (real_order_id,))

        cur.execute("UPDATE production_orders SET stage = 'جاهز للتسليم 📦', progress = 95, status = 'In Progress', updated_at = CURRENT_TIMESTAMP WHERE order_id = %s OR production_order_no = %s;", (real_order_id, f"PO-{order_no}"))

    return {"success": True, "message": f"تم إلغاء تسليم الطلب {order_no} وإعادته إلى قائمة الطلبات الجاهزة 🔄"}

