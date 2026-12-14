# services/pg/pg_expenses_post.py
# Double-entry ledger posting, payment voucher issuing, and IFRS reversal for operating expenses

from .db_pool import get_db_cursor, clean_str, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import (
    resolve_account_id, resolve_cash_account_by_currency,
    resolve_exchange_rate, resolve_leaf_account, normalize_currency_code,
)
from .pg_audit import log_audit_event, get_active_user_context, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines, post_journal_entry_atomic
from services.security import assert_period_open, assert_sufficient_cash_balance
from .pg_budget_engine import check_budget_control


def post_expense_to_ledger(cur, exp_data, user_id=None):
    """ترحيل القيد المزدوج المتزن وسند الصرف وتحديث الأرصدة ذرياً بدقة Decimal مع قفل الفترة"""
    exp_id = clean_str(exp_data.get('id'))
    exp_no = clean_str(exp_data.get('expense_no') or exp_id)

    db_exp = None
    if exp_id or exp_no:
        cur.execute("SELECT * FROM expenses WHERE id = %s OR expense_no = %s LIMIT 1 FOR UPDATE;", (exp_id or '', exp_no or ''))
        db_exp = cur.fetchone()

    source_data = dict(db_exp) if db_exp else exp_data
    exp_id = source_data.get('id') or exp_id
    exp_no = source_data.get('expense_no') or exp_no or exp_id

    cat = clean_str(source_data.get('category') or 'مصروفات تشغيلية')
    subtotal = to_dec(source_data.get('subtotal_amount') or source_data.get('amount') or 0)
    net_amt = to_dec(source_data.get('net_amount') or 0)
    amt = net_amt if net_amt > DEC_0 else subtotal
    if amt <= DEC_0:
        raise ValueError(f"مبلغ المصروف {exp_no} غير صالح للترحيل (المبلغ يجب أن يكون أكبر من صفر)")

    base_curr = resolve_base_currency(cur)
    curr = normalize_currency_code(clean_str(source_data.get('currency') or base_curr)) or base_curr
    rate = to_dec(resolve_exchange_rate(cur, curr, float(to_dec(source_data.get('exchange_rate') or 1))))
    if rate <= DEC_0:
        rate = to_dec(1)
    base_amt = to_dec(source_data.get('base_amount') or 0)
    if base_amt <= DEC_0 or (curr != base_curr and base_amt == amt):
        base_amt = to_dec(amt * rate) if curr != base_curr else amt

    exp_date = clean_str(source_data.get('date') or source_data.get('expense_date')) or today_str()
    assert_period_open(cur, exp_date)

    pay_method = clean_str(source_data.get('payment_method') or 'نقد (كاش)')
    beneficiary = clean_str(source_data.get('beneficiary') or source_data.get('recipient') or cat)
    cost_center = clean_str(source_data.get('cost_center') or 'مشغل التفصيل والخياطة')
    ref_no = clean_str(source_data.get('reference_no') or '')

    exp_in = source_data.get('account_id')
    if exp_in and any(s in str(exp_in) for s in ['101', 'صندوق', 'خزينة', 'بنك']):
        exp_in = cat
    acc_id = resolve_account_id(cur, exp_in or cat)
    if not acc_id:
        cur.execute("SELECT id FROM chart_of_accounts WHERE is_postable = TRUE AND (account_category ILIKE 'Expenses' OR account_code LIKE '5%') ORDER BY level DESC, account_code ASC LIMIT 1;")
        r_acc = cur.fetchone()
        acc_id = r_acc['id'] if r_acc else None
    acc_id = resolve_leaf_account(cur, acc_id, curr)

    src_in = source_data.get('source_account_id') or source_data.get('payment_source') or source_data.get('source_acc')
    source_acc = resolve_account_id(cur, src_in, currency=curr) or resolve_cash_account_by_currency(cur, curr)
    source_acc = resolve_leaf_account(cur, source_acc, curr)
    assert_sufficient_cash_balance(cur, source_acc, base_amt)
    cost_center_id = clean_str(source_data.get('cost_center_id') or '') or None
    budget_warning = check_budget_control(cur, acc_id, cost_center_id, exp_date, base_amt)

    pay_id, pay_no = f"PAY-{exp_id}", f"PV-{exp_no}"
    v_notes = f"سند صرف مصروف {exp_no}: {cat}  {cost_center}" + (f" (مرجع: {ref_no})" if ref_no else "")
    cur.execute("SELECT id FROM payments WHERE id = %s OR payment_no = %s LIMIT 1;", (pay_id, pay_no))
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO payments (id, payment_no, payment_type, amount, currency, exchange_rate,
                base_amount, payment_method, reference_no, account_id, date, status, notes, party_name, target_account_id, created_by)
            VALUES (%s, %s, 'Payment', %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s, %s);
        """, (pay_id, pay_no, amt, curr, rate, base_amt, pay_method, ref_no or exp_id, source_acc, exp_date, v_notes, beneficiary, acc_id, user_id))

    auto_jv_no = f"JV-{exp_no}"
    cur.execute("SELECT id, status FROM journal_entries WHERE entry_no = %s OR id = %s LIMIT 1;", (auto_jv_no, f"JV-{exp_id}"))
    if not cur.fetchone():
        jv_id = f"JV-{exp_id}"
        post_journal_entry_atomic(
            cur, entry_id=jv_id, entry_no=auto_jv_no, entry_date=exp_date,
            description=f"قيد مصروف {exp_no}: {cat} ({beneficiary})", debit_account_id=acc_id, credit_account_id=source_acc,
            amount=amt, base_amount=base_amt, ref_type='Expense', ref_id=exp_id, currency=curr, exchange_rate=rate,
            notes=v_notes, created_by=user_id,
            lines=[
                (acc_id, f"مدين - مصروف {cat} ({beneficiary})", amt, DEC_0, base_amt, DEC_0),
                (source_acc, f"دائن - سداد مصروف {exp_no} من الخزينة", DEC_0, amt, DEC_0, base_amt),
            ],
        )

    cur.execute("UPDATE expenses SET status = 'posted', approved_at = CURRENT_TIMESTAMP WHERE id = %s AND LOWER(COALESCE(status, '')) != 'posted';", (exp_id,))
    cur.execute("UPDATE expense_transactions SET status = 'posted', approved_at = CURRENT_TIMESTAMP WHERE id = %s AND LOWER(COALESCE(status, '')) != 'posted';", (exp_id,))
    refresh_chart_balances_atomic(cur)
    res = {"status": "posted", "voucher_no": pay_no, "entry_no": auto_jv_no, "account_id": acc_id, "source_account_id": source_acc, "message": f"تم ترحيل المصروف {exp_no} وسند الصرف {pay_no} بنجاح "}
    if budget_warning:
        res["budget_warning"] = budget_warning
    return res


def reverse_expense_atomic(payload):
    """عكس مصروف تشغيلي مرحّل بقيد عكسي متوازن وفق معايير IFRS وحارس Migration 011"""
    data = payload.get('data') or payload
    target = clean_str(data.get('id') or data.get('expense_id') or data.get('expense_no'))
    reason = clean_str(data.get('reason') or 'عكس مصروف تشغيلي')
    raw_uid = clean_str(data.get('user_id') or data.get('reversed_by') or get_active_user_context('admin'))
    if not target:
        raise ValueError("معرف المصروف مطلوب لتنفيذ العكس المحاسبي")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT * FROM expenses WHERE id = %s OR expense_no = %s LIMIT 1 FOR UPDATE;", (target, target))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"المصروف [{target}] غير موجود")
        exp_id, exp_no = row['id'], row.get('expense_no') or row['id']
        st = str(row.get('status') or '').lower()
        if st == 'reversed':
            raise ValueError(f"المصروف ({exp_no}) تم عكسه مسبقاً ولا يمكن تكرار العكس")
        if st not in ('posted', 'paid'):
            raise ValueError(f"المصروف ({exp_no}) غير مرحّل (الحالة: {st})؛ استخدم إلغاء المسودة بدلاً من العكس")

        assert_period_open(cur, row.get('date'))
        assert_period_open(cur, None)
        u_id = resolve_active_user_id(cur, raw_uid)
        cur.execute("SET LOCAL app.allow_expense_reversal = 'on';")
        from .pg_ifrs_reversal import reverse_journals_by_ref

        rev_jvs = [r for r in (reverse_journals_by_ref(cur, exp_id, ref_type='Expense', rev_ref_type='Expense_Reversal', desc_prefix=f"عكس مصروف {exp_no}: {reason}", user_id=u_id) or []) if r]
        rev_no = rev_jvs[0] if rev_jvs else f"REV-JV-{exp_no}"

        cur.execute("""
            UPDATE payments
            SET status = 'reversed', reversal_reason = %s, reversed_at = CURRENT_TIMESTAMP,
                reversed_by = %s, reversal_entry_id = %s, notes = COALESCE(notes, '') || %s
            WHERE (id = %s OR payment_no = %s) AND LOWER(COALESCE(status, '')) != 'reversed';
        """, (reason, u_id, rev_no, f" | [ملغى بعكس المصروف {rev_no}]", f"PAY-{exp_id}", f"PV-{exp_no}"))

        cur.execute("UPDATE expenses SET status = 'reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;", (f" | [معكوس: {reason}]", exp_id))
        cur.execute("UPDATE expense_transactions SET status = 'reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;", (f" | [معكوس: {reason}]", exp_id))

        refresh_chart_balances_atomic(cur)
        log_audit_event('expenses', exp_id, 'REVERSE', old_values={'status': 'posted', 'amount': float(to_dec(row.get('amount')))},
            new_values={'status': 'reversed', 'reversal_entry_no': rev_no, 'reason': reason},
            user_id=u_id, document_no=exp_no, details=f"عكس المصروف {exp_no} بقيد {rev_no}: {reason}", cur=cur)

    return {"success": True, "id": exp_id, "expense_no": exp_no, "status": "reversed", "reversal_entry_no": rev_no}
