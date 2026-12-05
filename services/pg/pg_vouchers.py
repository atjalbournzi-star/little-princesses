# services/pg/pg_vouchers.py
# Payment & Receipt vouchers, balanced Decimal journal entries, IFRS immutability & audit

from decimal import Decimal, InvalidOperation
from .db_pool import get_db_cursor, clean_str, today_str
from .account_resolver import (
    resolve_exchange_rate, resolve_account_id, resolve_leaf_account,
    resolve_receiving_account, resolve_customer_advance_account,
    resolve_receivables_account, resolve_payables_account,
)
from .pg_vouchers_query import get_vouchers, get_voucher_card_data
from .pg_financial_sync import sync_customer_order_from_voucher
from .pg_purchase_settlement import resolve_purchase_for_voucher, assert_purchase_payment_within_due, sync_purchase_payment_status, compute_purchase_fx_settlement, post_realized_fx_entry
from .decimal_math import DEC_0, resolve_base_currency, to_dec
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_vouchers_reverse import reverse_voucher
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from services.security import assert_period_open, assert_sufficient_cash_balance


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
    """إصدار سند مالي وترحيل القيد المزدوج بدقة Decimal مع منع تعديل السند المؤكد"""
    data = payload.get('data') or payload
    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')

    pay_id = clean_str(data.get('id') or data.get('voucher_id'))
    pay_no = clean_str(data.get('payment_no') or data.get('voucher_no') or data.get('v_no'))
    raw_type = clean_str(data.get('voucher_type') or data.get('payment_type') or data.get('v_type') or 'سند قبض')
    is_rcpt = ('قبض' in raw_type or raw_type.lower() in ('receipt', 'receipt_voucher', 'rv') or (pay_no and str(pay_no).upper().startswith('RV')))
    p_type, v_type = ('Receipt', 'سند قبض') if is_rcpt else ('Payment', 'سند صرف')

    raw_amt = data.get('amount')
    try:
        amt_dec = to_dec(Decimal(str(raw_amt if raw_amt not in (None, '') else 0)))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("مبلغ السند يجب أن يكون أكبر من الصفر")
    if amt_dec <= DEC_0:
        raise ValueError("مبلغ السند يجب أن يكون أكبر من الصفر")

    curr = clean_str(data.get('currency') or '')
    raw_rate = to_dec(data.get('exchange_rate') or 1)
    pay_method = normalize_payment_method(data.get('payment_method') or data.get('pay_method'))
    p_date = clean_str(data.get('date') or data.get('date_created')) or today_str()
    notes = clean_str(data.get('notes') or '')
    party_val = clean_str(data.get('party') or data.get('party_name') or '')
    target_acc_input = clean_str(data.get('target_acc') or data.get('target_account_id') or data.get('target_account') or '')
    cust_id = clean_str(data.get('customer_id') or '') or None
    supp_id = clean_str(data.get('supplier_id') or '') or None

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, p_date)
        base_curr = resolve_base_currency(cur)
        curr = curr or base_curr
        resolved_user = resolve_active_user_id(cur, raw_uid)
        rate_dec = to_dec(resolve_exchange_rate(cur, curr, float(raw_rate)))
        rate_dec = rate_dec if rate_dec > DEC_0 else to_dec(1)
        base_dec = to_dec(amt_dec * rate_dec) if curr != base_curr else amt_dec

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
            default_target = resolve_customer_advance_account(cur) if ('عربون' in notes or 'حجز' in notes or data.get('is_advance') or target_acc_input in ('202', 'ACC-202')) else resolve_receivables_account(cur)
        else:
            default_target = resolve_payables_account(cur)
        resolved_target_acc = resolve_account_id(cur, target_acc_input, default_id=default_target) if target_acc_input else default_target
        resolved_target_acc = resolve_leaf_account(cur, resolved_target_acc or default_target, curr)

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

        if (pay_id and not pay_id.startswith(('RV-NEW', 'PV-NEW'))) or (pay_no and not pay_no.startswith(('RV-NEW', 'PV-NEW'))):
            cur.execute("SELECT id, payment_no, status FROM payments WHERE id = %s OR payment_no = %s LIMIT 1 FOR UPDATE;", (pay_id or '', pay_no or ''))
            ex = cur.fetchone()
            if ex and str(ex.get('status') or '').lower() in ('confirmed', 'posted', 'reversed'):
                raise ValueError(f"مخالفة معايير المحاسبة (IFRS): السند المالي ({ex.get('payment_no') or ex['id']}) مؤكد ومقفل ضد التعديل المباشر؛ استخدم الإلغاء العكسي.")

        seq_key = 'RV' if is_rcpt else 'PV'
        pay_no = get_next_sequence_number(cur, seq_key, fallback_prefix=f"{seq_key}-")
        pay_id = pay_no

        deb_acc = resolved_cash_acc if p_type == 'Receipt' else resolved_target_acc
        crd_acc = resolved_target_acc if p_type == 'Receipt' else resolved_cash_acc
        assert_sufficient_cash_balance(cur, crd_acc, base_dec)

        fx_info = {'ap_clear_base': base_dec, 'fx_diff_base': DEC_0, 'fx_acc': None, 'fx_type': None}
        if resolved_invoice_id:
            pur_sum = assert_purchase_payment_within_due(cur, resolved_invoice_id, base_dec, pay_orig_amt=amt_dec, pay_currency=curr)
            fx_info = compute_purchase_fx_settlement(cur, linked_pur, amt_dec, curr, base_dec, base_curr, pur_sum)

        cur.execute("""
            INSERT INTO payments (
                id, payment_no, invoice_id, customer_id, supplier_id, payment_type, amount, currency,
                exchange_rate, base_amount, payment_method, account_id, date, status, notes,
                party_name, target_account_id, order_id, reference_no, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s, %s, %s, %s)
            RETURNING *, payment_no as voucher_no, payment_type as voucher_type;
        """, (pay_id, pay_no, resolved_invoice_id, cust_id, supp_id, p_type, amt_dec, curr, rate_dec, base_dec, pay_method, resolved_cash_acc, p_date, notes, party_val, resolved_target_acc, resolved_order_id, order_ref or None, resolved_user))
        res = dict(cur.fetchone())

        if p_type == 'Receipt' and cust_id:
            cur.execute("UPDATE customers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_dec, cust_id))
            sync_customer_order_from_voucher(cur, cust_id, voucher_amount=float(base_dec), voucher_id=pay_id, voucher_no=pay_no, notes=notes, pay_method=pay_method, p_date=p_date)
        elif p_type == 'Payment' and supp_id:
            cur.execute("UPDATE suppliers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (fx_info['ap_clear_base'], supp_id))
        if resolved_invoice_id:
            res['invoice_payment_status'] = sync_purchase_payment_status(cur, resolved_invoice_id)

        auto_jv_no, jv_id = f"AUTO-VCH-{pay_no}", f"JV-{pay_id}"
        cur.execute("""
            INSERT INTO journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Payment', %s, %s, %s, 'Posted', %s, %s);
        """, (jv_id, auto_jv_no, p_date, f"{v_type} رقم {pay_no}: {party_val or 'طرف عام'}", deb_acc, crd_acc, amt_dec, amt_dec, base_dec, pay_id, curr, rate_dec, f"سند {pay_no} - {party_val or 'طرف عام'}", resolved_user))
        insert_sorted_journal_lines(cur, jv_id, [
            (deb_acc, f"مدين - {v_type} {pay_no} ({party_val or 'طرف عام'})", amt_dec, DEC_0, base_dec, DEC_0),
            (crd_acc, f"دائن - {v_type} {pay_no} ({party_val or 'طرف عام'})", DEC_0, amt_dec, DEC_0, base_dec),
        ])
        if p_type == 'Payment' and fx_info['fx_diff_base'] != DEC_0:
            fx_jv_no = post_realized_fx_entry(cur, pay_id, pay_no, p_date, deb_acc, fx_info, base_curr, party_val, resolved_user)
            res.update({'fx_diff_yer': float(fx_info['fx_diff_base']), 'fx_type': fx_info['fx_type'], 'fx_entry_no': fx_jv_no})
        refresh_chart_balances_atomic(cur)

        log_audit_event(entity_type='payments', entity_id=pay_id, action='INSERT',
            new_values={'payment_no': pay_no, 'amount': float(amt_dec), 'currency': curr, 'party': party_val, 'type': p_type},
            user_id=resolved_user, document_no=pay_no, details=f"إصدار {v_type} رقم {pay_no} بمبلغ {float(amt_dec)} {curr}", cur=cur)

        res.update({'voucher_no': pay_no, 'payment_no': pay_no, 'v_no': pay_no, 'id': pay_id, 'entry_no': auto_jv_no})
        if res.get('created_at'):
            res['created_at'] = str(res['created_at'])
        return res


def delete_voucher(payload):
    """إلغاء آمن ومحكوم للسند المالي دون مساس بسلامة الحسابات"""
    return reverse_voucher(payload)
