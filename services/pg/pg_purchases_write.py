# services/pg/pg_purchases_write.py
# Purchase invoices creation, stock valuation, inventory receipt, and atomic posting

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, clean_num, today_str
from .decimal_math import DEC_0, DEC_4, DEC_6, to_dec, allocate_exact, resolve_base_currency
from .account_resolver import (
    resolve_exchange_rate, resolve_account_id, resolve_cash_account_by_currency,
    resolve_inventory_account, resolve_payables_account
)
from .pg_audit import log_audit_event, get_active_user_context
from .pg_sequences import get_next_sequence_number
from .pg_purchases_posting import post_purchase_journal, post_purchase_payment
from .pg_purchases_update import update_purchase
from .pg_vat import apply_vat_to_lines
from services.security import assert_period_open, assert_sufficient_cash_balance


def add_purchase(payload):
    data = payload.get('data') or payload
    p_id = clean_str(data.get('id') or data.get('purchase_id'))
    if p_id and not p_id.startswith('PUR-NEW') and not p_id.startswith('BILL-'):
        return update_purchase(payload)
    raw_items = data.get('items')
    items = []
    if isinstance(raw_items, list) and len(raw_items) > 0:
        for itm in raw_items:
            i_name = clean_str(itm.get('item_name') or itm.get('item') or itm.get('name') or '')
            if not i_name: continue
            raw_q = itm['qty'] if ('qty' in itm and itm['qty'] not in (None, '')) else (itm['quantity'] if ('quantity' in itm and itm['quantity'] not in (None, '')) else 1)
            i_qty = to_dec(raw_q)
            if i_qty <= DEC_0: raise ValueError("كمية الصنف في فاتورة المشتريات يجب أن تكون أكبر من الصفر")
            raw_c = itm['cost'] if ('cost' in itm and itm['cost'] not in (None, '')) else (itm['price'] if ('price' in itm and itm['price'] not in (None, '')) else (itm['unit_price'] if ('unit_price' in itm and itm['unit_price'] not in (None, '')) else 0))
            i_cost = to_dec(raw_c)
            if i_cost < DEC_0: raise ValueError("سعر الوحدة في فاتورة المشتريات لا يمكن أن يكون سالباً")
            raw_tp = itm.get('total_price')
            i_tot = to_dec(raw_tp) if raw_tp not in (None, '') else to_dec(i_qty * i_cost)
            items.append({'item_name': i_name, 'unit': clean_str(itm.get('unit') or 'متر'), 'quantity': i_qty, 'unit_price': i_cost, 'total_price': i_tot, 'tax_category': itm.get('tax_category') or itm.get('vat_category'), 'tax_rate': itm.get('tax_rate') or itm.get('vat_rate'), 'notes': clean_str(itm.get('notes') or '')})
    else:
        s_name = clean_str(data.get('item_name') or data.get('fabric_name') or data.get('item') or '')
        if s_name:
            s_qty = max(DEC_4, to_dec(data.get('quantity') or data.get('qty') or 1))
            s_cost = max(DEC_0, to_dec(data.get('unit_price') or data.get('cost_per_unit') or data.get('price') or 0))
            raw_st = data.get('original_amount') or data.get('total_amount')
            s_tot = to_dec(raw_st) if raw_st not in (None, '') else to_dec(s_qty * s_cost)
            items.append({'item_name': s_name, 'unit': clean_str(data.get('unit') or 'متر'), 'quantity': s_qty, 'unit_price': s_cost, 'total_price': s_tot if s_tot > DEC_0 else to_dec(s_qty * s_cost), 'tax_category': data.get('tax_category') or data.get('vat_category'), 'tax_rate': data.get('tax_rate') or data.get('vat_rate'), 'notes': clean_str(data.get('notes') or '')})
    if not items:
        raise ValueError("بنود فاتورة المشتريات فارغة! يرجى إضافة صنف واحد على الأقل")
    total_qty = sum((i['quantity'] for i in items), DEC_0)
    items_total = sum((i['total_price'] for i in items), DEC_0)
    orig_amt = to_dec(data.get('original_amount')) if data.get('original_amount') not in (None, '') else items_total
    header_name = items[0]['item_name'] if len(items) == 1 else " + ".join([i['item_name'] for i in items])[:245]
    header_unit = items[0]['unit'] if all(i.get('unit') == items[0].get('unit') for i in items) else 'مشكل'
    header_price = to_dec(orig_amt / total_qty) if total_qty > DEC_0 else DEC_0
    discount = to_dec(data.get('discount') or data.get('discount_amount') or 0)
    shipping_cost = to_dec(data.get('shipping_cost') or data.get('freight_cost') or 0)
    transfer_fee = to_dec(data.get('transfer_fee') or data.get('transfer_fees') or 0)
    if discount < DEC_0 or shipping_cost < DEC_0 or transfer_fee < DEC_0 or discount > orig_amt:
        raise ValueError("قيم الخصم أو الشحن أو رسوم التحويل غير صالحة (لا يُسمح بالسالب أو بخصم يتجاوز الإجمالي)")
    pay_method = clean_str(data.get('payment_method') or data.get('pay_type') or 'نقدي')
    pay_source_raw = clean_str(data.get('payment_account_code') or data.get('payment_source') or data.get('account_id') or '')
    transfer_no = clean_str(data.get('transaction_ref') or data.get('transaction_id') or data.get('transfer_no') or '')
    receipt_url = clean_str(data.get('receipt_attachment') or data.get('receipt_url') or data.get('image_path') or '')
    invoice_image_url = clean_str(data.get('invoice_attachment') or data.get('invoice_image_url') or data.get('invoice_url') or data.get('bill_attachment') or '')
    notes = clean_str(data.get('notes') or '')
    inv_date = clean_str(data.get('invoice_date') or data.get('date')) or today_str()
    curr_raw = clean_str(data.get('currency') or data.get('Original_Currency') or '')
    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, inv_date)
        base_curr = resolve_base_currency(cur)
        curr = 'SAR' if 'SAR' in curr_raw.upper() else ('USD' if 'USD' in curr_raw.upper() else (curr_raw.upper() if len(curr_raw) == 3 else base_curr))
        rate = to_dec(resolve_exchange_rate(cur, curr, clean_num(data.get('exchange_rate') or 1.0)), DEC_6)
        tax_orig = apply_vat_to_lines(items, discount)
        inv_cap_orig = max(DEC_0, to_dec((orig_amt + shipping_cost + transfer_fee) - discount))
        net_paid_orig = to_dec(inv_cap_orig + tax_orig)
        items_amt_yer, tax_yer, inv_cap_yer = to_dec(orig_amt * rate), to_dec(tax_orig * rate), to_dec(inv_cap_orig * rate)
        net_paid_yer = grand_total_yer = to_dec(inv_cap_yer + tax_yer)

        from .pg_audit import resolve_active_user_id
        resolved_user = resolve_active_user_id(cur, clean_str(data.get('user_id') or data.get('created_by')))

        wh_in = clean_str(data.get('warehouse_id') or data.get('warehouse') or data.get('location') or '')
        cur.execute("SELECT id, name, account_id FROM warehouses WHERE id = %s OR code = %s OR name = %s LIMIT 1;", (wh_in, wh_in, wh_in))
        wh_row = cur.fetchone()
        if not wh_row:
            cur.execute("SELECT id, name, account_id FROM warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh_row = cur.fetchone()
        if not wh_row:
            raise ValueError("لا يوجد أي مستودع نشط معرف في جدول المستودعات (warehouses)")
        warehouse_id = wh_row['id']
        inv_acc = wh_row.get('account_id')
        if not inv_acc:
            from .pg_warehouse_accounts import create_or_link_warehouse_account
            inv_acc = create_or_link_warehouse_account(cur, warehouse_id, wh_row['name'], user_id=resolved_user)

        supp_acc = resolve_payables_account(cur)
        cash_acc = resolve_account_id(cur, pay_source_raw, currency=curr) or resolve_cash_account_by_currency(cur, curr)
        if not inv_acc or not supp_acc:
            raise ValueError("تعذر تحديد حسابات المخزون أو الموردين من شجرة الحسابات")

        supp_id, supp_name = clean_str(data.get('supplier_id') or ''), clean_str(data.get('supplier_name') or data.get('supplier') or '')
        supp_phone = clean_str(data.get('supplier_phone') or data.get('phone') or '')
        if not supp_name and not supp_id:
            raise ValueError("اسم المورد مطلوب لإصدار فاتورة المشتريات")
        if supp_id:
            cur.execute("SELECT id, name FROM suppliers WHERE id = %s LIMIT 1;", (supp_id,))
            s_row = cur.fetchone()
            if not s_row and supp_name:
                cur.execute("SELECT id, name FROM suppliers WHERE name = %s LIMIT 1;", (supp_name,))
                s_row = cur.fetchone()
                if s_row: supp_id = s_row['id']
        elif supp_name:
            cur.execute("SELECT id, name FROM suppliers WHERE name = %s LIMIT 1;", (supp_name,))
            s_row = cur.fetchone()
            if s_row: supp_id = s_row['id']

        if not supp_id:
            supp_id = get_next_sequence_number(cur, 'SUP', fallback_prefix='SUP-')
            cur.execute("""
                INSERT INTO suppliers (id, name, phone, city, address, current_balance, is_active, created_at, updated_at, created_by)
                VALUES (%s, %s, %s, %s, %s, 0.0, TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, %s);
            """, (supp_id, supp_name, supp_phone, clean_str(data.get('city') or ''), clean_str(data.get('address') or ''), resolved_user))

        e_id, e_no = clean_str(data.get('id') or data.get('purchase_id')), clean_str(data.get('invoice_no') or data.get('bill_no'))
        ex_pur = None
        if e_id or (e_no and not e_no.startswith('PUR-NEW') and not e_no.startswith('BILL-')):
            cur.execute("SELECT id, invoice_no FROM purchases WHERE id = %s OR invoice_no = %s LIMIT 1 FOR UPDATE;", (e_id, e_no))
            ex_pur = cur.fetchone()

        if ex_pur:
            raise ValueError(f"مخالفة معايير المحاسبة (IFRS): فاتورة المشتريات ({ex_pur.get('invoice_no')}) مرحّلة ومقفلة ضد التعديل المباشر.")
        else:
            inv_no = get_next_sequence_number(cur, 'PUR', fallback_prefix='PUR-')
            pur_id = inv_no

        is_credit = ('آجل' in pay_method) or ('credit' in pay_method.lower())
        pay_status = 'Unpaid' if is_credit else 'Paid'
        pay_acc_code = supp_acc if is_credit else cash_acc

        due_date_val = clean_str(data.get('due_date')) or None
        cur.execute("""
            INSERT INTO purchases (
                id, invoice_no, supplier_id, supplier_name, supplier_phone, invoice_date, due_date, item_name, unit, quantity,
                unit_price, currency, exchange_rate, original_amount, discount, amount_yer, shipping_cost, transfer_fee, tax_amount,
                grand_total_yer, payment_method, payment_account_code, transaction_ref, invoice_attachment, receipt_attachment,
                receipt_status, payment_status, created_by, notes, warehouse_id, created_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s::date, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Received', %s, %s, %s, %s, CURRENT_TIMESTAMP
            ) ON CONFLICT (id) DO UPDATE SET
                supplier_id = EXCLUDED.supplier_id, supplier_name = EXCLUDED.supplier_name, quantity = EXCLUDED.quantity,
                unit_price = EXCLUDED.unit_price, original_amount = EXCLUDED.original_amount, discount = EXCLUDED.discount,
                shipping_cost = EXCLUDED.shipping_cost, transfer_fee = EXCLUDED.transfer_fee, amount_yer = EXCLUDED.amount_yer,
                grand_total_yer = EXCLUDED.grand_total_yer, payment_method = EXCLUDED.payment_method, notes = EXCLUDED.notes,
                warehouse_id = EXCLUDED.warehouse_id
            RETURNING *;
        """, (pur_id, inv_no, supp_id, supp_name, supp_phone, inv_date, due_date_val, header_name, header_unit, total_qty, header_price, curr, rate, orig_amt, discount, items_amt_yer, shipping_cost, transfer_fee, tax_orig, grand_total_yer, pay_method, pay_acc_code, transfer_no, invoice_image_url, receipt_url, pay_status, resolved_user, notes, warehouse_id))
        res = dict(cur.fetchone())

        cur.execute("SELECT inventory_id, quantity FROM purchase_items WHERE purchase_id = %s ORDER BY inventory_id ASC;", (pur_id,))
        for prev in cur.fetchall():
            if prev.get('inventory_id') and float(prev.get('quantity') or 0) > 0:
                cur.execute("UPDATE inventory SET quantity = GREATEST(0, quantity - %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (float(prev['quantity']), prev['inventory_id']))

        cur.execute("DELETE FROM purchase_items WHERE purchase_id = %s;", (pur_id,))
        cur.execute("DELETE FROM inventory_transactions WHERE reference_type = 'purchases' AND reference_id = %s;", (pur_id,))
        cur.execute("DELETE FROM stock_movements WHERE reference_type = 'purchases' AND reference_id = %s;", (pur_id,))

        saved_items = []
        line_yer_shares = allocate_exact(inv_cap_yer, [i['total_price'] for i in items])
        for idx, itm in sorted(enumerate(items), key=lambda pair: str(pair[1].get('item_name') or '')):
            line_total_yer = line_yer_shares[idx]
            it_cost_yer = to_dec(line_total_yer / itm['quantity']) if itm['quantity'] > DEC_0 else DEC_0
            cur.execute("SELECT id, quantity, unit_cost FROM inventory WHERE name = %s OR item_code = %s LIMIT 1 FOR UPDATE;", (itm['item_name'], itm['item_name']))
            inv_row = cur.fetchone()
            if inv_row:
                inv_id = inv_row['id']
                old_q, old_c = to_dec(inv_row['quantity']), to_dec(inv_row['unit_cost'])
                new_q = old_q + itm['quantity']
                new_c = to_dec(((old_q * old_c) + line_total_yer) / new_q) if new_q > DEC_0 else it_cost_yer
                cur.execute("UPDATE inventory SET quantity = %s, unit_cost = %s, location = %s, status = 'Available', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_q, new_c, warehouse_id, inv_id))
            else:
                inv_id = get_next_sequence_number(cur, 'MAT', fallback_prefix='MAT-')
                cur.execute("INSERT INTO inventory (id, item_code, name, type, category, unit, quantity, reserved_qty, unit_cost, currency, supplier_id, location, status) VALUES (%s, %s, %s, 'Fabric', 'أقمشة فاخرة', %s, %s, 0.0, %s, %s, %s, %s, 'Available');", (inv_id, inv_id, itm['item_name'], itm['unit'], itm['quantity'], it_cost_yer, base_curr, supp_id, warehouse_id))
            cur.execute("""
                INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
                VALUES (%s, %s, %s, %s, 0.0, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id, warehouse_id, inventory_id) DO UPDATE SET
                    quantity = warehouse_stock.quantity + EXCLUDED.quantity,
                    updated_at = CURRENT_TIMESTAMP;
            """, (f"WS-{inv_id}-{warehouse_id}", warehouse_id, inv_id, itm['quantity']))
            sm_id = get_next_sequence_number(cur, 'SM', fallback_prefix='SM-')
            cur.execute("""
                INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_id, reference_type, notes, created_by, transaction_date, created_at)
                VALUES (%s, %s, %s, 'PURCHASE_IN', %s, %s, %s, 'purchases', %s, %s, %s, CURRENT_TIMESTAMP);
            """, (sm_id, inv_id, warehouse_id, itm['quantity'], it_cost_yer, pur_id, f"توريد مشتريات {inv_no}", resolved_user, inv_date))

            p_item_id = f"{pur_id}-ITM-{idx + 1}"
            cur.execute("INSERT INTO purchase_items (id, purchase_id, inventory_id, item_name, unit, quantity, unit_price, total_price, tax_category, tax_rate, tax_amount, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);", (p_item_id, pur_id, inv_id, itm['item_name'], itm['unit'], itm['quantity'], itm['unit_price'], itm['total_price'], itm['tax_category'], itm['tax_rate'], itm['tax_amount'], itm.get('notes') or f"صنف فاتورة {inv_no}"))
            saved_items.append({"id": p_item_id, "item_name": itm['item_name'], "unit": itm['unit'], "quantity": itm['quantity'], "unit_price": itm['unit_price'], "total_price": itm['total_price'], "warehouse_id": warehouse_id})

        post_purchase_journal(cur, pur_id, inv_no, inv_date, supp_id, supp_name, net_paid_orig, net_paid_yer, curr, rate, inv_acc, supp_acc, resolved_user, tax_orig=tax_orig, tax_yer=tax_yer, inv_cap_orig=inv_cap_orig, inv_cap_yer=inv_cap_yer)

        if not is_credit:
            assert_sufficient_cash_balance(cur, cash_acc, net_paid_yer)
            post_purchase_payment(cur, pur_id, inv_no, inv_date, supp_id, supp_name, net_paid_orig, net_paid_yer, curr, rate, pay_method, cash_acc, supp_acc, transfer_no, resolved_user)
        elif supp_id:
            cur.execute("UPDATE suppliers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (net_paid_yer, supp_id))

        log_audit_event('purchases', pur_id, 'UPDATE' if ex_pur else 'INSERT', old_values=dict(ex_pur) if ex_pur else None, new_values={'invoice_no': inv_no, 'supplier': supp_name, 'grand_total_yer': str(grand_total_yer)}, user_id=resolved_user, document_no=inv_no, details=f"فاتورة مشتريات {inv_no} من {supp_name}", cur=cur)

        res['invoice_no'], res['bill_no'], res['purchase_no'], res['id'], res['items'] = inv_no, inv_no, inv_no, pur_id, saved_items
        if res.get('created_at'): res['created_at'] = str(res['created_at'])
        if res.get('invoice_date'): res['invoice_date'] = str(res['invoice_date'])
        return res
