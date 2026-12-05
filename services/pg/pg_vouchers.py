# services/pg/pg_vouchers.py
# Payment & Receipt vouchers, automated balanced journal entries, reversals & audit
from decimal import Decimal, InvalidOperation
from .db_pool import get_db_cursor, clean_str, clean_num, generate_id, today_str
from .account_resolver import (
    resolve_exchange_rate, resolve_account_id, resolve_leaf_account,
    resolve_receiving_account, resolve_customer_advance_account,
    resolve_receivables_account, resolve_payables_account
)
from .pg_vouchers_query import get_vouchers, get_voucher_card_data
from .pg_financial_sync import sync_customer_order_from_voucher
from .pg_purchase_settlement import resolve_purchase_for_voucher, assert_purchase_payment_within_due, sync_purchase_payment_status
from .decimal_math import resolve_base_currency, to_dec
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, get_active_user_context, resolve_active_user_id
from .pg_vouchers_reverse import reverse_voucher
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from services.security import assert_period_open

def normalize_payment_method(raw_m):
    """توحيد اسم طريقة الدفع وإزالة أي تفاصيل حساب أو مبالغ"""
    s = clean_str(raw_m).lower()
    if not s: return 'نقد (كاش)'
    if any(k in s for k in ['صندوق', 'نقد', 'كاش', 'cash', 'نقدي']): return 'نقد (كاش)'
    if any(k in s for k in ['بنك', 'حوالة', 'تحويل', 'bank', 'transfer']): return 'حوالة بنكية'
    if any(k in s for k in ['شبكة', 'بطاقة', 'مدى', 'pos', 'card', 'visa']): return 'شبكة / بطاقة'
    if any(k in s for k in ['آجل', 'حساب', 'شيك', 'credit']): return 'آجل (على الحساب)'
    return 'نقد (كاش)'

def add_voucher(payload):
    """إصدار أو تعديل سند مالي وترحيل القيد المحاسبي المزدوج آلياً مع الترقيم المتسلسل والتدقيق"""
    data = payload.get('data') or payload
    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')

    pay_id = clean_str(data.get('id') or data.get('voucher_id'))
    pay_no = clean_str(data.get('payment_no') or data.get('voucher_no') or data.get('v_no'))
    raw_type = clean_str(data.get('voucher_type') or data.get('payment_type') or data.get('v_type') or 'سند قبض')
    is_rcpt = ('قبض' in raw_type or raw_type.lower() in ('receipt', 'receipt_voucher', 'rv') or (pay_no and str(pay_no).upper().startswith('RV')))
    p_type = 'Receipt' if is_rcpt else 'Payment'
    v_type = 'سند قبض' if is_rcpt else 'سند صرف'
    raw_amt = data.get('amount')
    try:
        amt_dec = Decimal(str(raw_amt if raw_amt not in (None, '') else 0))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("مبلغ السند يجب أن يكون أكبر من الصفر")
    if amt_dec <= Decimal('0'):
        raise ValueError("مبلغ السند يجب أن يكون أكبر من الصفر")
    amt = float(amt_dec)
    curr = clean_str(data.get('currency') or '')
    rate = clean_num(data.get('exchange_rate') or 1.0)
    base_amt = clean_num(data.get('base_amount') or (amt * rate))
    pay_method = normalize_payment_method(data.get('payment_method') or data.get('pay_method'))
    p_date = clean_str(data.get('date') or data.get('date_created')) or today_str()
    notes = clean_str(data.get('notes') or '')
    party_val = clean_str(data.get('party') or data.get('party_name') or '')
    target_acc_input = clean_str(data.get('target_acc') or data.get('target_account_id') or data.get('target_account') or '')
    cust_id = clean_str(data.get('customer_id') or '') or None
    supp_id = clean_str(data.get('supplier_id') or '') or None

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, p_date)
        base_curr = resolve_base_currency(cur); curr = curr or base_curr
        resolved_user = resolve_active_user_id(cur, raw_uid)
        rate = resolve_exchange_rate(cur, curr, rate)
        base_amt = float(to_dec(amt_dec * to_dec(rate))) if curr != base_curr else float(to_dec(amt_dec))

        raw_cash = data.get('account_id') or data.get('acc_code') or data.get('source_acc')
        resolved_cash_acc = None
        if raw_cash:
            cur.execute("SELECT id FROM chart_of_accounts WHERE (id = %s OR account_code = %s) AND is_postable = TRUE AND is_active = TRUE LIMIT 1;", (clean_str(raw_cash), clean_str(raw_cash)))
            acc_row = cur.fetchone()
            resolved_cash_acc = acc_row['id'] if acc_row else resolve_account_id(cur, raw_cash, currency=curr)
        if not resolved_cash_acc:
            resolved_cash_acc = resolve_receiving_account(cur, pay_method, curr)
        resolved_cash_acc = resolve_leaf_account(cur, resolved_cash_acc, curr)

        if p_type == 'Receipt':
            if 'عربون' in notes or 'حجز' in notes or data.get('is_advance') or target_acc_input in ('202', 'ACC-202'):
                default_target = resolve_customer_advance_account(cur)
            else:
                default_target = resolve_receivables_account(cur)
        else:
            default_target = resolve_payables_account(cur)

        resolved_target_acc = resolve_account_id(cur, target_acc_input, default_id=default_target) if target_acc_input else default_target
        if not resolved_target_acc:
            resolved_target_acc = default_target
        resolved_target_acc = resolve_leaf_account(cur, resolved_target_acc, curr)

        if cust_id:
            cur.execute("SELECT id FROM customers WHERE id = %s LIMIT 1;", (cust_id,))
            if not cur.fetchone(): cust_id = None
        if not cust_id and is_rcpt and party_val:
            cur.execute("SELECT id FROM customers WHERE name = %s OR phone = %s LIMIT 1;", (party_val, party_val))
            c_row = cur.fetchone()
            if c_row: cust_id = c_row['id']
        linked_pur = resolve_purchase_for_voucher(cur, data) if p_type == 'Payment' else None
        resolved_invoice_id = linked_pur['id'] if linked_pur else None
        if linked_pur and not supp_id: supp_id = linked_pur.get('supplier_id')
        if linked_pur and not party_val: party_val = linked_pur.get('supplier_name') or ''
        if supp_id:
            cur.execute("SELECT id FROM suppliers WHERE id = %s LIMIT 1;", (supp_id,))
            if not cur.fetchone(): supp_id = None
        if not supp_id and not is_rcpt and party_val:
            cur.execute("SELECT id FROM suppliers WHERE name = %s OR phone = %s LIMIT 1;", (party_val, party_val))
            s_row = cur.fetchone()
            if s_row: supp_id = s_row['id']

        order_ref = clean_str(data.get('order_id') or data.get('order_no') or data.get('reference_no') or '')
        resolved_order_id = None
        if order_ref and not order_ref.startswith('ORD-CUST-'):
            cur.execute("SELECT id FROM orders WHERE id = %s OR order_no = %s LIMIT 1;", (order_ref, order_ref))
            o_row = cur.fetchone()
            if o_row: resolved_order_id = o_row['id']
        if not resolved_order_id and cust_id:
            cur.execute("SELECT id FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 1;", (cust_id,))
            o_row = cur.fetchone()
            if o_row: resolved_order_id = o_row['id']

        existing_v = None
        if pay_id and not pay_id.startswith('RV-NEW') and not pay_id.startswith('PV-NEW'):
            cur.execute("SELECT id, amount, base_amount, exchange_rate, payment_type, customer_id, supplier_id, payment_no FROM payments WHERE id = %s LIMIT 1 FOR UPDATE;", (pay_id,))
            existing_v = cur.fetchone()

        if existing_v:
            pay_id = existing_v['id']
            pay_no = existing_v.get('payment_no') or pay_no
            old_amt = clean_num(existing_v.get('base_amount') or (clean_num(existing_v.get('amount') or 0.0) * (clean_num(existing_v.get('exchange_rate') or 1.0) or 1.0)))
            if old_amt > 0:
                if existing_v.get('payment_type') == 'Receipt' and existing_v.get('customer_id'):
                    cur.execute("UPDATE customers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (old_amt, existing_v['customer_id']))
                elif existing_v.get('payment_type') == 'Payment' and existing_v.get('supplier_id'):
                    cur.execute("UPDATE suppliers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (old_amt, existing_v['supplier_id']))
        else:
            # التوليد الذري المركزي للرقم المتسلسل الرسمي للسند مرة واحدة وإعادة استخدامه
            seq_key = 'RV' if is_rcpt else 'PV'
            pay_no = get_next_sequence_number(cur, seq_key, fallback_prefix=f"{seq_key}-")
            pay_id = pay_no

        if resolved_invoice_id:
            assert_purchase_payment_within_due(cur, resolved_invoice_id, base_amt, exclude_payment_id=(existing_v['id'] if existing_v else None))
        query = """
            INSERT INTO payments (
                id, payment_no, invoice_id, customer_id, supplier_id, payment_type, amount, currency,
                exchange_rate, base_amount, payment_method, account_id, date, status, notes,
                party_name, target_account_id, order_id, reference_no, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                payment_no = EXCLUDED.payment_no, invoice_id = COALESCE(EXCLUDED.invoice_id, payments.invoice_id),
                customer_id = COALESCE(EXCLUDED.customer_id, payments.customer_id), supplier_id = COALESCE(EXCLUDED.supplier_id, payments.supplier_id),
                payment_type = EXCLUDED.payment_type, amount = EXCLUDED.amount, currency = EXCLUDED.currency,
                exchange_rate = EXCLUDED.exchange_rate, base_amount = EXCLUDED.base_amount, payment_method = EXCLUDED.payment_method,
                account_id = EXCLUDED.account_id, date = EXCLUDED.date, notes = EXCLUDED.notes,
                party_name = EXCLUDED.party_name, target_account_id = EXCLUDED.target_account_id,
                order_id = COALESCE(EXCLUDED.order_id, payments.order_id), reference_no = COALESCE(EXCLUDED.reference_no, payments.reference_no),
                created_by = COALESCE(payments.created_by, EXCLUDED.created_by)
            RETURNING *, payment_no as voucher_no, payment_type as voucher_type;
        """
        cur.execute(query, (pay_id, pay_no, resolved_invoice_id, cust_id, supp_id, p_type, amt, curr, rate, base_amt, pay_method, resolved_cash_acc, p_date, notes, party_val, resolved_target_acc, resolved_order_id, order_ref or None, resolved_user))
        res = dict(cur.fetchone())

        if amt > 0:
            if p_type == 'Receipt' and cust_id:
                cur.execute("UPDATE customers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_amt, cust_id))
                sync_customer_order_from_voucher(cur, cust_id, voucher_amount=base_amt, voucher_id=pay_id, voucher_no=pay_no, notes=notes, pay_method=pay_method, p_date=p_date)
            elif p_type == 'Payment' and supp_id:
                cur.execute("UPDATE suppliers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_amt, supp_id))
            if resolved_invoice_id: res['invoice_payment_status'] = sync_purchase_payment_status(cur, resolved_invoice_id)

            auto_jv_no = f"AUTO-VCH-{pay_no}"
            deb_acc = resolved_cash_acc if p_type == 'Receipt' else resolved_target_acc
            crd_acc = resolved_target_acc if p_type == 'Receipt' else resolved_cash_acc

            cur.execute("""
                INSERT INTO journal_entries (
                    id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                    amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Payment', %s, %s, %s, 'Posted', %s, %s)
                ON CONFLICT (entry_no) DO UPDATE SET
                    amount = EXCLUDED.amount, total_amount = EXCLUDED.total_amount, base_amount = EXCLUDED.base_amount,
                    debit_account_id = EXCLUDED.debit_account_id, credit_account_id = EXCLUDED.credit_account_id,
                    currency = EXCLUDED.currency, exchange_rate = EXCLUDED.exchange_rate, description = EXCLUDED.description,
                    notes = EXCLUDED.notes, created_by = COALESCE(journal_entries.created_by, EXCLUDED.created_by);
            """, (f"JV-{pay_id}", auto_jv_no, p_date, f"{v_type} رقم {pay_no}: {party_val or 'طرف عام'}", deb_acc, crd_acc, amt, amt, base_amt, pay_id, curr, rate, f"سند {pay_no} - {party_val or 'طرف عام'}", resolved_user))

            cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (auto_jv_no,))
            actual_entry_id = cur.fetchone()['id']
            cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (actual_entry_id,))
            insert_sorted_journal_lines(cur, actual_entry_id, [
                (deb_acc, f"مدين - {v_type} {pay_no} ({party_val or 'طرف عام'})", amt, 0.0, base_amt, 0.0),
                (crd_acc, f"دائن - {v_type} {pay_no} ({party_val or 'طرف عام'})", 0.0, amt, 0.0, base_amt),
            ])
            refresh_chart_balances_atomic(cur)

        # توثيق الحدث في سجل التدقيق الآلي المركزي
        log_audit_event(
            entity_type='payments',
            entity_id=pay_id,
            action='UPDATE' if existing_v else 'INSERT',
            new_values={'payment_no': pay_no, 'amount': amt, 'currency': curr, 'party': party_val, 'type': p_type},
            user_id=resolved_user,
            document_no=pay_no,
            details=f"إصدار {v_type} رقم {pay_no} بمبلغ {amt} {curr} للطرف {party_val or 'عام'}",
            cur=cur
        )

        res['voucher_no'] = pay_no
        res['payment_no'] = pay_no
        res['v_no'] = pay_no
        res['id'] = pay_id
        res['entry_no'] = f"AUTO-VCH-{pay_no}"
        if res.get('created_at'): res['created_at'] = str(res['created_at'])
        return res

def delete_voucher(payload):
    """إلغاء آمن ومحكوم للسند المالي دون مساس بسلامة الحسابات"""
    return reverse_voucher(payload)
