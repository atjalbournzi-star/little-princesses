# services/pg/pg_receipt_sync.py
# Double-entry sync service for customer advance receipts (Liability Account, <= 220 lines)

from .db_pool import clean_str, generate_id, today_str, logger
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .account_resolver import resolve_receiving_account, resolve_customer_advance_account, resolve_exchange_rate, resolve_cash_account_by_currency
from services.security import assert_period_open


def normalize_payment_method(raw_m):
    s = clean_str(raw_m).lower()
    if not s or any(k in s for k in ['صندوق', 'نقد', 'كاش', 'cash', 'نقدي']):
        return 'نقد (كاش)'
    if any(k in s for k in ['بنك', 'حوالة', 'تحويل', 'bank', 'transfer']):
        return 'حوالة بنكية'
    if any(k in s for k in ['شبكة', 'بطاقة', 'مدى', 'pos', 'card', 'visa']):
        return 'شبكة / بطاقة'
    return 'آجل (على الحساب)' if any(k in s for k in ['آجل', 'حساب', 'شيك', 'credit']) else 'نقد (كاش)'


def sync_advance_receipt(cur, data):
    """مزامنة وترحيل قيد مزدوج متوازن لسند قبض العربون وتحديث شجرة الحسابات ذرياً دون ازدواجية"""
    raw_ord = clean_str(data.get('order_id')) or clean_str(data.get('order_no'))
    cust_id = clean_str(data.get('customer_id')) or None
    p_name = clean_str(data.get('party_name') or data.get('customer_name') or 'العميل')
    if not cust_id and p_name and p_name != 'العميل':
        cur.execute("SELECT id FROM customers WHERE name = %s OR phone = %s LIMIT 1;", (p_name, p_name))
        c_row = cur.fetchone()
        if c_row: cust_id = c_row['id']
    order_id = None
    if raw_ord and not raw_ord.startswith('ORD-CUST-'):
        cur.execute("SELECT id FROM orders WHERE id = %s OR order_no = %s LIMIT 1;", (raw_ord, raw_ord))
        o_r = cur.fetchone()
        if o_r: order_id = o_r['id']
    if not order_id and cust_id:
        cur.execute("SELECT id FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 1;", (cust_id,))
        o_r = cur.fetchone()
        if o_r: order_id = o_r['id']

    base_curr = resolve_base_currency(cur)
    amt_dec = to_dec(data.get('amount') or data.get('deposit') or data.get('paid_amount') or 0)
    curr = clean_str(data.get('currency') or base_curr).replace('', '').replace('$', '').strip() or base_curr
    rate_dec = to_dec(data.get('exchange_rate') or resolve_exchange_rate(cur, curr))
    rate_dec = rate_dec if rate_dec > DEC_0 else to_dec(1)
    base_dec = to_dec(data.get('base_amount')) if data.get('base_amount') not in (None, '') else to_dec(amt_dec * rate_dec)
    pay_m = normalize_payment_method(data.get('payment_method') or data.get('pay_method'))
    p_date = clean_str(data.get('date') or data.get('order_date')) or today_str()
    notes = clean_str(data.get('notes') or f"سند قبض عربون مبيعات - العميل {p_name}")
    user_id = resolve_active_user_id(cur, clean_str(data.get('created_by') or data.get('user_id') or ''))

    cash_acc = clean_str(data.get('account_id') or data.get('cash_acc')) or resolve_receiving_account(cur, pay_m, curr)
    tgt_acc = clean_str(data.get('target_account_id')) or resolve_customer_advance_account(cur)
    custom_id = clean_str(data.get('id') or data.get('payment_id'))
    custom_no = clean_str(data.get('payment_no') or data.get('voucher_no'))

    ex_pay = None
    if custom_id or custom_no:
        cur.execute("SELECT * FROM payments WHERE (id = %s OR payment_no = %s) AND payment_type = 'Receipt' AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed') FOR UPDATE LIMIT 1;", (custom_id, custom_no))
        ex_pay = cur.fetchone()
    if not ex_pay and order_id:
        cur.execute("SELECT * FROM payments WHERE order_id = %s AND payment_type = 'Receipt' AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed') FOR UPDATE LIMIT 1;", (order_id,))
        ex_pay = cur.fetchone()
    if not ex_pay and not order_id and cust_id and ('عربون' in notes or 'حجز' in notes):
        cur.execute("SELECT * FROM payments WHERE customer_id = %s AND order_id IS NULL AND payment_type = 'Receipt' AND LOWER(COALESCE(status, '')) NOT IN ('cancelled', 'reversed') AND (notes ILIKE '%%عربون%%' OR notes ILIKE '%%حجز%%') ORDER BY created_at DESC FOR UPDATE LIMIT 1;", (cust_id,))
        ex_pay = cur.fetchone()

    if amt_dec <= DEC_0:
        if ex_pay:
            from .pg_ifrs_reversal import reverse_journals_by_ref
            reverse_journals_by_ref(cur, ex_pay['id'], rev_ref_type='Receipt_Reversal', desc_prefix=f"عكس سند قبض {ex_pay.get('payment_no') or ex_pay['id']}", user_id=user_id)
            cur.execute("UPDATE payments SET status = 'Cancelled', notes = COALESCE(notes, '') || ' | [ملغى بتصفير الدفعة]' WHERE id = %s;", (ex_pay['id'],))
            refresh_chart_balances_atomic(cur)
        return None

    assert_period_open(cur, p_date)
    if ex_pay and str(ex_pay.get('status') or '').lower() in ('confirmed', 'posted'):
        fin_same = (to_dec(ex_pay.get('amount') or 0) == amt_dec and to_dec(ex_pay.get('base_amount') or 0) == base_dec and clean_str(ex_pay.get('currency')) == curr
                    and clean_str(ex_pay.get('account_id')) == cash_acc and clean_str(ex_pay.get('target_account_id')) == tgt_acc
                    and str(ex_pay.get('date') or '')[:10] == str(p_date)[:10] and clean_str(ex_pay.get('order_id') or '') == clean_str(order_id or ex_pay.get('order_id') or ''))
        if fin_same:
            return dict(ex_pay)
        from .pg_ifrs_reversal import reverse_journals_by_ref
        reverse_journals_by_ref(cur, ex_pay['id'], rev_ref_type='Receipt_Reversal', desc_prefix=f"عكس لتعديل سند قبض {ex_pay.get('payment_no') or ex_pay['id']}", user_id=user_id)
        cur.execute("UPDATE payments SET status = 'Reversed', notes = COALESCE(notes, '') || ' | [معكوس لإعادة الإصدار]' WHERE id = %s;", (ex_pay['id'],))
        ex_pay = None

    if ex_pay:
        pay_id, pay_no = ex_pay['id'], ex_pay.get('payment_no') or custom_no or get_next_sequence_number(cur, 'RV', fallback_prefix='RV-')
        cur.execute("""UPDATE payments SET payment_no = %s, amount = %s, currency = %s, exchange_rate = %s, base_amount = %s,
            payment_method = %s, account_id = %s, target_account_id = %s, date = %s, notes = %s, party_name = %s,
            customer_id = COALESCE(%s, customer_id), order_id = COALESCE(%s, order_id), status = 'Confirmed'
            WHERE id = %s RETURNING *;""", (pay_no, amt_dec, curr, rate_dec, base_dec, pay_m, cash_acc, tgt_acc, p_date, notes, p_name, cust_id, order_id, pay_id))
        res = dict(cur.fetchone())
    else:
        pay_no = get_next_sequence_number(cur, 'RV', fallback_prefix='RV-')
        pay_id = pay_no
        cur.execute("""INSERT INTO payments (id, payment_no, customer_id, order_id, payment_type, amount, currency,
            exchange_rate, base_amount, payment_method, account_id, target_account_id, date, status, notes, party_name, created_by)
            VALUES (%s, %s, %s, %s, 'Receipt', %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s) RETURNING *;""",
            (pay_id, pay_no, cust_id, order_id, amt_dec, curr, rate_dec, base_dec, pay_m, cash_acc, tgt_acc, p_date, notes, p_name, user_id))
        res = dict(cur.fetchone())
    jv_no, jv_id = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-'), f"JV-{pay_no}"
    jv_lines = [
        (cash_acc, f"مدين - عربون عميل {p_name} ({pay_no})", amt_dec, DEC_0, base_dec, DEC_0),
        (tgt_acc, f"دائن - أمانات وعرابين فساتين ({p_name})", DEC_0, amt_dec, DEC_0, base_dec),
    ]
    from .pg_ifrs_reversal import sync_or_repost_receipt_journal
    sync_or_repost_receipt_journal(cur, jv_id, jv_no, p_date, f"سند قبض عربون {pay_no}: {p_name}",
        jv_lines, pay_id, curr, rate_dec, notes, user_id, cash_acc, tgt_acc, amt_dec, base_dec)

    refresh_chart_balances_atomic(cur)

    log_audit_event(cur=cur, entity_type='payments', entity_id=pay_id, action='UPDATE' if ex_pay else 'INSERT', new_values={'payment_no': pay_no, 'amount': float(amt_dec), 'currency': curr}, user_id=user_id, document_no=pay_no, details=f"سند قبض عربون {pay_no} للعميل {p_name}")
    log_audit_event(cur=cur, entity_type='journal_entries', entity_id=jv_id, action='INSERT', new_values={'entry_no': jv_no, 'amount': float(amt_dec), 'base_amount': float(base_dec)}, user_id=user_id, document_no=jv_no, details=f"قيد يومية مزدوج {jv_no} لسند {pay_no}")

    if cust_id and not data.get('skip_sync_order'):
        try:
            from .pg_financial_sync import sync_customer_order_from_voucher
            sync_customer_order_from_voucher(cur, cust_id, voucher_amount=float(amt_dec), voucher_id=pay_id, voucher_no=pay_no, notes=notes, pay_method=pay_m, p_date=p_date)
        except Exception as ex:
            logger.warning(f"Financial sync notice: {ex}")
    return res


def recalculate_advance_deposits(cur):
    """إعادة احتساب وتصحيح رصيد حساب العربون في شجرة الحسابات بناءً على كافة سندات العربون المسجلة"""
    base_curr = resolve_base_currency(cur)
    tgt_acc = resolve_customer_advance_account(cur)
    cur.execute("""
        SELECT id, payment_no, customer_id, party_name, amount, currency, exchange_rate, base_amount,
               account_id, target_account_id, date, notes
        FROM payments
        WHERE payment_type = 'Receipt' AND status != 'reversed'
          AND (target_account_id = %s OR notes ILIKE '%%عربون%%' OR notes ILIKE '%%حجز%%' OR payment_no ILIKE 'RV-CUST-%%');
    """, (tgt_acc,))
    rows = cur.fetchall()
    tot_adv = DEC_0
    for r in rows:
        b_amt = to_dec(r.get('base_amount') or r.get('amount') or 0)
        tot_adv += b_amt
        cur.execute("UPDATE payments SET target_account_id = %s WHERE id = %s;", (tgt_acc, r['id']))
        jv_no = f"AUTO-VCH-{r['payment_no']}"
        cash_acc = r.get('account_id') or resolve_cash_account_by_currency(cur, r.get('currency'))
        p_name = r.get('party_name') or 'العميل'
        amt = to_dec(r.get('amount') or b_amt)
        curr = r.get('currency') or base_curr
        rate = to_dec(r.get('exchange_rate') or 1)
        p_date = str(r.get('date') or today_str())
        notes = r.get('notes') or f"سند قبض عربون مبيعات - {p_name}"

        cur.execute("""INSERT INTO journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Receipt', %s, %s, %s, 'Posted', %s)
            ON CONFLICT (tenant_id, entry_no) DO UPDATE SET credit_account_id = %s, base_amount = EXCLUDED.base_amount;""",
            (f"JV-{r['id']}", jv_no, p_date, f"سند قبض عربون {r['payment_no']}: {p_name}", cash_acc, tgt_acc, amt, amt, b_amt, r['id'], curr, rate, notes, tgt_acc))
        cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (jv_no,))
        j_id = cur.fetchone()['id']
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (j_id,))
        cur.execute("INSERT INTO journal_entry_lines (id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base) VALUES (%s, %s, %s, %s, %s, 0.0, %s, 0.0);", (generate_id("JVL"), j_id, cash_acc, f"مدين - عربون عميل {p_name}", amt, b_amt))
        cur.execute("INSERT INTO journal_entry_lines (id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base) VALUES (%s, %s, %s, %s, 0.0, %s, 0.0, %s);", (generate_id("JVL"), j_id, tgt_acc, f"دائن - أمانات وعرابين فساتين ({p_name})", amt, b_amt))

    distinct_custs = {r['customer_id'] for r in rows if r.get('customer_id')}
    from .pg_financial_sync import sync_customer_order_from_voucher
    for cid in distinct_custs:
        try:
            sync_customer_order_from_voucher(cur, cid)
        except Exception:
            pass
    refresh_chart_balances_atomic(cur)
    cur.execute("SELECT COALESCE(current_balance, 0.0) AS bal FROM chart_of_accounts WHERE id = %s LIMIT 1;", (tgt_acc,))
    net_adv = to_dec((cur.fetchone() or {}).get('bal') or 0)
    logger.info(f" تم تصحيح رصيد حساب العربونات في شجرة الحسابات: {float(net_adv):,.2f} {base_curr}")
    sync_all_unvouchered_advances(cur)
    return {"total_advances": float(net_adv), "gross_advances": float(tot_adv), "settled": float(max(DEC_0, tot_adv - net_adv)), "count": len(rows), "synced_customers": len(distinct_custs)}


def sync_all_unvouchered_advances(cur):
    """مزامنة خلفية للطلبات والعملاء الذين لديهم مبالغ عربون مدفوعة لم يُنشأ لها سند قبض أو قيد محاسبي"""
    base_curr = resolve_base_currency(cur)
    cur.execute("""
        SELECT o.id, o.order_no, o.customer_id, o.currency, o.exchange_rate, o.payment_method,
               o.order_date, o.delivery_date, COALESCE(o.deposit_amount, o.paid_amount, 0.0) as deposit,
               c.name as customer_name
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.id
        WHERE COALESCE(o.deposit_amount, o.paid_amount, 0.0) > 0
          AND NOT EXISTS (
              SELECT 1 FROM payments p
              WHERE (p.order_id = o.id OR p.order_id = o.order_no) AND p.payment_type = 'Receipt'
          );
    """)
    vouchered_count = 0
    for o in cur.fetchall():
        dep = to_dec(o['deposit'])
        if dep > DEC_0:
            sync_advance_receipt(cur, {
                'order_id': o['id'], 'order_no': o['order_no'], 'customer_id': o['customer_id'],
                'party_name': o['customer_name'] or 'العميل', 'amount': dep,
                'currency': o['currency'] or base_curr, 'exchange_rate': o.get('exchange_rate'),
                'payment_method': o.get('payment_method') or 'نقد (كاش)',
                'date': str(o.get('order_date') or today_str()),
                'notes': f"سند قبض عربون مرحل آلياً للطلب {o['order_no']}",
            })
            vouchered_count += 1
    return {"synced_orders": vouchered_count}


def recalculate_advance_deposits_action(payload=None):
    from .db_pool import get_db_cursor
    with get_db_cursor(commit=True) as cur:
        return recalculate_advance_deposits(cur)
