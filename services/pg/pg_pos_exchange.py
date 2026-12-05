# services/pg/pg_pos_exchange.py
# Atomic POS Size Exchange (ACID Stock Return/Issue + Cross-Warehouse COGS & Price Settlement)

from decimal import Decimal, ROUND_HALF_UP
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .pg_sequences import get_next_sequence_number
from .account_resolver import (
    resolve_receiving_account, resolve_sales_revenue_account, resolve_leaf_account,
    resolve_account_id, resolve_inventory_account
)
from .pg_wip_accounting import resolve_cogs_account
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_pos import _sync_inventory_avg_cost
from .pg_audit import log_audit_event, resolve_active_user_id
from .decimal_math import resolve_base_currency
from services.security import assert_period_open

DEC_4 = Decimal('0.0001')


def _d(val):
    return Decimal(str(val if val not in (None, '') else 0)).quantize(DEC_4, rounding=ROUND_HALF_UP)


def _post_exchange_lines(cur, jv_no, ex_date, desc, dr_main, cr_main, amount, ref_type, ref_id, base_curr, lines):
    amt = _d(amount)
    if amt <= 0 or not lines:
        return None
    cur.execute("""
        INSERT INTO public.journal_entries (
            id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1.0, 'Posted', %s);
    """, (jv_no, jv_no, ex_date, desc, dr_main, cr_main, amt, amt, amt, ref_type, ref_id, base_curr, desc))
    insert_sorted_journal_lines(cur, jv_no, lines)
    return jv_no


def exchange_pos_size_atomic(payload):
    """استبدال مقاس بمقاس آخر في فاتورة سابقة ذرياً مع التسوية المالية والمحاسبية"""
    data = payload.get('data') or payload
    order_ref = clean_str(data.get('order_id') or data.get('order_no'))
    old_var_id = clean_str(data.get('old_variant_id'))
    new_var_id = clean_str(data.get('new_variant_id'))
    qty = max(Decimal('1.0000'), _d(data.get('quantity') or 1))
    pay_method = clean_str(data.get('payment_method') or 'نقد (كاش)')
    notes = clean_str(data.get('notes') or '')
    raw_uid = clean_str(data.get('user_id') or data.get('created_by') or '')

    if not order_ref or not old_var_id or not new_var_id:
        raise ValueError("رقم الفاتورة والمقاس القديم والمقاس الجديد مطلوبة")
    if old_var_id == new_var_id:
        raise ValueError("لا يمكن استبدال المقاس بنفسه؛ يرجى اختيار مقاس أو لون مختلف")

    ex_date = clean_str(data.get('exchange_date') or data.get('date')) or today_str()
    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, ex_date)
        base_curr = resolve_base_currency(cur)
        resolved_uid = resolve_active_user_id(cur, raw_uid)

        cur.execute("SELECT * FROM public.orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;", (order_ref, order_ref))
        ord_row = cur.fetchone()
        if not ord_row:
            raise ValueError(f"الفاتورة غير موجودة: {order_ref}")
        st_l = str(ord_row.get('status') or '').strip().lower()
        pst_l = str(ord_row.get('production_status') or '').strip().lower()
        if st_l in ('returned', 'مرتجع', 'مرتجعة', 'cancelled', 'ملغى', 'ملغي') or pst_l in ('returned', 'cancelled'):
            raise ValueError(f"لا يمكن استبدال مقاس لفاتورة مرتجعة أو ملغاة ({ord_row['order_no']})")
        order_id, order_no = ord_row['id'], ord_row['order_no']

        cur.execute("SELECT * FROM public.order_items WHERE order_id = %s AND variant_id = %s LIMIT 1 FOR UPDATE;", (order_id, old_var_id))
        oi_row = cur.fetchone()
        if not oi_row or _d(oi_row['quantity']) < qty:
            raise ValueError("المقاس المحدد غير موجود في بنود هذه الفاتورة بالكمية المطلوبة")

        for vid in sorted([old_var_id, new_var_id]):
            cur.execute("SELECT id FROM public.product_variants WHERE id = %s LIMIT 1 FOR UPDATE;", (vid,))
        cur.execute("SELECT * FROM public.product_variants WHERE id = %s LIMIT 1;", (old_var_id,))
        old_v = cur.fetchone()
        cur.execute("SELECT * FROM public.product_variants WHERE id = %s LIMIT 1;", (new_var_id,))
        new_v = cur.fetchone()
        if not old_v or not new_v:
            raise ValueError("تعذر العثور على بيانات أحد المقاسات")
        if _d(new_v['stock_qty']) < qty:
            raise ValueError(f"المقاس الجديد [{new_v['age_size']}] غير متوفر بالكمية المطلوبة (المتوفر: {float(new_v['stock_qty']):g})")

        old_inv_id, new_inv_id = old_v['inventory_id'], new_v['inventory_id']
        for iid in sorted({old_inv_id, new_inv_id}):
            cur.execute("SELECT id, quantity, unit_cost FROM public.inventory WHERE id = %s LIMIT 1 FOR UPDATE;", (iid,))
        cur.execute("SELECT id, quantity, unit_cost FROM public.inventory WHERE id = %s;", (old_inv_id,))
        old_inv = cur.fetchone()
        cur.execute("SELECT id, quantity, unit_cost FROM public.inventory WHERE id = %s;", (new_inv_id,))
        new_inv = cur.fetchone()
        old_wh, new_wh = old_v.get('warehouse_id') or 'WH-SHOWROOM', new_v.get('warehouse_id') or 'WH-SHOWROOM'

        # 1. Return old variant (+qty) & deduct new variant (-qty)
        cur.execute("UPDATE public.product_variants SET stock_qty = stock_qty + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (qty, old_var_id))
        cur.execute("""
            INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
            VALUES (%s, %s, %s, %s, 0.0, CURRENT_TIMESTAMP)
            ON CONFLICT (warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP;
        """, (f"WS-{old_inv_id}-{old_wh}", old_wh, old_inv_id, qty))
        cur.execute("UPDATE public.inventory SET quantity = quantity + %s, status = 'Available', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (qty, old_inv_id))

        cur.execute("UPDATE public.product_variants SET stock_qty = stock_qty - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (qty, new_var_id))
        cur.execute("UPDATE public.warehouse_stock SET quantity = quantity - %s, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (qty, new_wh, new_inv_id))
        cur.execute("UPDATE public.inventory SET quantity = quantity - %s, status = CASE WHEN (quantity - %s) <= 0 THEN 'OutOfStock' ELSE status END, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (qty, qty, new_inv_id))
        for iid, inv_r in [(old_inv_id, old_inv), (new_inv_id, new_inv)]:
            _sync_inventory_avg_cost(cur, iid, inv_r['quantity'], inv_r['unit_cost'], 0, 0)

        # 2. Log inventory movements
        old_cost, new_cost = _d(old_v['cost_price']), _d(new_v['cost_price'])
        old_val, new_val = (old_cost * qty).quantize(DEC_4, rounding=ROUND_HALF_UP), (new_cost * qty).quantize(DEC_4, rounding=ROUND_HALF_UP)
        cur.execute("INSERT INTO public.inventory_transactions (id, inventory_id, variant_id, warehouse_id, transaction_type, quantity, unit_cost, reference_id, reference_type, notes, created_by) VALUES (%s, %s, %s, %s, 'EXCHANGE_IN', %s, %s, %s, 'orders', %s, %s);",
                    (get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-'), old_inv_id, old_var_id, old_wh, qty, old_cost, order_id, f"إرجاع استبدال مقاس {old_v['age_size']} للفاتورة {order_no}", resolved_uid))
        cur.execute("INSERT INTO public.inventory_transactions (id, inventory_id, variant_id, warehouse_id, transaction_type, quantity, unit_cost, reference_id, reference_type, notes, created_by) VALUES (%s, %s, %s, %s, 'EXCHANGE_OUT', %s, %s, %s, 'orders', %s, %s);",
                    (get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-'), new_inv_id, new_var_id, new_wh, -qty, new_cost, order_id, f"صرف استبدال مقاس {new_v['age_size']} للفاتورة {order_no}", resolved_uid))

        # 3. Controlled update of order_items & orders (guarded by GUC)
        old_u_price, new_u_price = _d(oi_row['unit_price']), _d(new_v['selling_price'])
        price_diff = ((new_u_price - old_u_price) * qty).quantize(DEC_4, rounding=ROUND_HALF_UP)
        cur.execute("SET LOCAL app.allow_order_transition = 'on';")
        if _d(oi_row['quantity']) == qty:
            cur.execute("""
                UPDATE public.order_items SET variant_id = %s, age_size = %s, color_name = %s, selected_color = %s, sku = %s, barcode = %s,
                    unit_price = %s, cost_price = %s, total_price = %s, total_amount = %s, notes = COALESCE(notes, '') || %s WHERE id = %s;
            """, (new_var_id, new_v['age_size'], new_v.get('color_name'), new_v.get('color_name'), new_v['sku'], new_v['barcode'], new_u_price, new_cost, (new_u_price * qty).quantize(DEC_4), (new_u_price * qty).quantize(DEC_4), f" | استبدال من {old_v['age_size']} إلى {new_v['age_size']}", oi_row['id']))
        else:
            rem_q = _d(oi_row['quantity']) - qty
            cur.execute("UPDATE public.order_items SET quantity = %s, total_price = %s, total_amount = %s WHERE id = %s;", (rem_q, (rem_q * old_u_price).quantize(DEC_4), (rem_q * old_u_price).quantize(DEC_4), oi_row['id']))
            cur.execute("INSERT INTO public.order_items (id, order_id, product_id, variant_id, age_size, color_name, selected_color, sku, barcode, product_name, quantity, unit_price, cost_price, total_price, total_amount, paid_amount, remaining_amount, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0.0, %s);",
                        (generate_id("OITM"), order_id, oi_row.get('product_id'), new_var_id, new_v['age_size'], new_v.get('color_name'), new_v.get('color_name'), new_v['sku'], new_v['barcode'], oi_row.get('product_name'), qty, new_u_price, new_cost, (new_u_price * qty).quantize(DEC_4), (new_u_price * qty).quantize(DEC_4), (new_u_price * qty).quantize(DEC_4), f"استبدال مقاس من {old_v['age_size']}"))

        new_tot, new_paid = max(Decimal('0.0000'), _d(ord_row['total_amount']) + price_diff), max(Decimal('0.0000'), _d(ord_row['paid_amount']) + price_diff)
        cur.execute("UPDATE public.orders SET variant_id = %s, subtotal = subtotal + %s, total_amount = %s, paid_amount = %s, base_amount = %s, notes = COALESCE(notes, '') || %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
                    (new_var_id, price_diff, new_tot, new_paid, new_tot, f" | استبدال مقاس ({old_v['age_size']} -> {new_v['age_size']}) {notes}".strip(), order_id))

        # 4. Financial & Cross-Warehouse COGS journal settlement
        rev_acc = resolve_leaf_account(cur, resolve_sales_revenue_account(cur), base_curr)
        raw_ex_acc = clean_str(data.get('account_id') or '')
        cash_acc = resolve_leaf_account(cur, resolve_account_id(cur, raw_ex_acc, currency=base_curr) if raw_ex_acc else resolve_receiving_account(cur, pay_method, base_curr), base_curr)
        cogs_acc = resolve_leaf_account(cur, resolve_cogs_account(cur), base_curr)
        cur.execute("SELECT account_id FROM public.warehouses WHERE id = %s LIMIT 1;", (old_wh,))
        old_wh_acc = resolve_leaf_account(cur, (cur.fetchone() or {}).get('account_id') or resolve_inventory_account(cur, old_wh), base_curr)
        cur.execute("SELECT account_id FROM public.warehouses WHERE id = %s LIMIT 1;", (new_wh,))
        new_wh_acc = resolve_leaf_account(cur, (cur.fetchone() or {}).get('account_id') or resolve_inventory_account(cur, new_wh), base_curr)

        jv_price_no = None
        if price_diff != 0:
            jv_price_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            abs_p = abs(price_diff)
            if price_diff > 0:
                _post_exchange_lines(cur, jv_price_no, ex_date, f"تسوية فرق سعر استبدال مقاس ({order_no})", cash_acc, rev_acc, abs_p, 'POSExchange', order_id, base_curr, [
                    (cash_acc, f"تحصيل فرق استبدال مقاس {order_no}", abs_p, Decimal('0.0000'), abs_p, Decimal('0.0000')),
                    (rev_acc, f"إيراد فرق استبدال مقاس {order_no}", Decimal('0.0000'), abs_p, Decimal('0.0000'), abs_p),
                ])
                v_no = get_next_sequence_number(cur, 'RV', fallback_prefix='RV-')
                cur.execute("INSERT INTO public.payments (id, payment_no, order_id, customer_id, payment_type, amount, currency, exchange_rate, base_amount, payment_method, reference_no, account_id, date, status, notes, target_account_id, created_by) VALUES (%s, %s, %s, %s, 'Receipt', %s, %s, 1.0, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s);",
                            (v_no, v_no, order_id, ord_row.get('customer_id'), abs_p, base_curr, abs_p, pay_method, order_no, cash_acc, ex_date, f"تحصيل فرق استبدال مقاس {order_no}", rev_acc, resolved_uid))
            else:
                _post_exchange_lines(cur, jv_price_no, ex_date, f"رد فرق سعر استبدال مقاس ({order_no})", rev_acc, cash_acc, abs_p, 'POSExchange', order_id, base_curr, [
                    (rev_acc, f"خصم إيراد فرق استبدال {order_no}", abs_p, Decimal('0.0000'), abs_p, Decimal('0.0000')),
                    (cash_acc, f"صرف رد فرق استبدال {order_no}", Decimal('0.0000'), abs_p, Decimal('0.0000'), abs_p),
                ])
                v_no = get_next_sequence_number(cur, 'PV', fallback_prefix='PV-')
                cur.execute("INSERT INTO public.payments (id, payment_no, order_id, customer_id, payment_type, amount, currency, exchange_rate, base_amount, payment_method, reference_no, account_id, date, status, notes, target_account_id, created_by) VALUES (%s, %s, %s, %s, 'Payment', %s, %s, 1.0, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s);",
                            (v_no, v_no, order_id, ord_row.get('customer_id'), abs_p, base_curr, abs_p, pay_method, order_no, cash_acc, ex_date, f"رد فرق استبدال مقاس {order_no}", rev_acc, resolved_uid))

        cogs_diff = (new_val - old_val).quantize(DEC_4, rounding=ROUND_HALF_UP)
        jv_cogs_no = None
        if old_wh_acc != new_wh_acc and (old_val > 0 or new_val > 0):
            jv_cogs_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            c_lines = []
            if old_val > 0: c_lines.append((old_wh_acc, f"مدين استرداد مخزون استبدال ({order_no})", old_val, Decimal('0.0000'), old_val, Decimal('0.0000')))
            if new_val > 0: c_lines.append((new_wh_acc, f"دائن صرف مخزون استبدال ({order_no})", Decimal('0.0000'), new_val, Decimal('0.0000'), new_val))
            if cogs_diff > 0: c_lines.append((cogs_acc, f"مدين فرق تكلفة COGS ({order_no})", cogs_diff, Decimal('0.0000'), cogs_diff, Decimal('0.0000')))
            elif cogs_diff < 0: c_lines.append((cogs_acc, f"دائن تخفيض COGS استبدال ({order_no})", Decimal('0.0000'), abs(cogs_diff), Decimal('0.0000'), abs(cogs_diff)))
            _post_exchange_lines(cur, jv_cogs_no, ex_date, f"تسوية تكلفة ومخزون استبدال عبر المستودعات ({order_no})", old_wh_acc, new_wh_acc, max(old_val, new_val), 'POSExchangeCOGS', order_id, base_curr, c_lines)
        elif cogs_diff != 0:
            jv_cogs_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            abs_c = abs(cogs_diff)
            if cogs_diff > 0:
                _post_exchange_lines(cur, jv_cogs_no, ex_date, f"تسوية تكلفة استبدال مقاس ({order_no})", cogs_acc, new_wh_acc, abs_c, 'POSExchangeCOGS', order_id, base_curr, [
                    (cogs_acc, f"مدين فرق تكلفة COGS ({order_no})", abs_c, Decimal('0.0000'), abs_c, Decimal('0.0000')),
                    (new_wh_acc, f"دائن فرق مخزون استبدال ({order_no})", Decimal('0.0000'), abs_c, Decimal('0.0000'), abs_c),
                ])
            else:
                _post_exchange_lines(cur, jv_cogs_no, ex_date, f"عكس فرق تكلفة استبدال مقاس ({order_no})", old_wh_acc, cogs_acc, abs_c, 'POSExchangeCOGS', order_id, base_curr, [
                    (old_wh_acc, f"مدين استرداد تكلفة مخزون ({order_no})", abs_c, Decimal('0.0000'), abs_c, Decimal('0.0000')),
                    (cogs_acc, f"دائن تخفيض COGS استبدال ({order_no})", Decimal('0.0000'), abs_c, Decimal('0.0000'), abs_c),
                ])

        refresh_chart_balances_atomic(cur)
        log_audit_event('orders', order_id, 'SIZE_EXCHANGE', user_id=resolved_uid, document_no=order_no, details=f"استبدال مقاس {old_v['age_size']} إلى {new_v['age_size']} (فرق السعر: {float(price_diff)})", cur=cur)
        return {
            "success": True, "order_id": order_id, "order_no": order_no, "old_variant_id": old_var_id, "new_variant_id": new_var_id,
            "price_diff": float(price_diff), "cogs_diff": float(cogs_diff), "jv_price_no": jv_price_no, "jv_cogs_no": jv_cogs_no,
            "message": f"تم استبدال المقاس من [{old_v['age_size']}] إلى [{new_v['age_size']}] وتسوية المخزون والحسابات بنجاح "
        }
