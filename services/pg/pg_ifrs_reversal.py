# services/pg/pg_ifrs_reversal.py
# Centralized IFRS journal reversal, idempotent receipt reposting, and employee deletion guard

import datetime
import uuid
from decimal import Decimal, ROUND_HALF_UP
from .db_pool import clean_str, to_decimal, generate_id
from .journal_lines_helper import insert_sorted_journal_lines
from erp_core.accounting.posting_contract import post_journal_entry, validate_balanced_journal_lines
from services.security import assert_period_open

Q4 = Decimal("0.0001")


def reverse_journal_row(cur, orig_jv, rev_ref_type, ref_id, desc_prefix, user_id=None):
    """عكس قيد يومية مرحّل بقيد عكسي متوازن بدقة Decimal، أو حذف المسودة فقط"""
    if not orig_jv:
        return None
    status = str(orig_jv.get('status') or '').strip()
    if status == 'Reversed':
        return None
    orig_id = orig_jv['id']
    orig_no = clean_str(orig_jv.get('entry_no') or orig_id)
    assert_period_open(cur, orig_jv.get('entry_date'))
    if status != 'Posted':
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (orig_id, orig_no))
        cur.execute("DELETE FROM journal_entries WHERE id = %s;", (orig_id,))
        return None

    assert_period_open(cur, datetime.date.today())
    cur.execute("SELECT * FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (orig_id, orig_no))
    orig_lines = cur.fetchall() or []
    rev_no = f"REV-{orig_no}"
    cur.execute("SELECT 1 FROM journal_entries WHERE entry_no = %s LIMIT 1;", (rev_no,))
    if cur.fetchone():
        rev_no = f"REV-{orig_no}-{uuid.uuid4().hex[:4].upper()}"

    desc = f"{desc_prefix} ({orig_no})"
    if orig_lines:
        rev_id = generate_id("JV")
        cur.execute("""
            INSERT INTO journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate,
                status, notes, created_by
            )
            VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Posted', %s, %s);
        """, (
            rev_id, rev_no, desc,
            orig_jv.get('credit_account_id'), orig_jv.get('debit_account_id'),
            to_decimal(orig_jv.get('amount')), to_decimal(orig_jv.get('total_amount')),
            to_decimal(orig_jv.get('base_amount')), rev_ref_type, ref_id,
            orig_jv.get('currency') or 'YER', to_decimal(orig_jv.get('exchange_rate') or 1),
            desc, user_id
        ))
        rev_lines = [
            (
                ol.get('account_id'),
                f"عكس - {ol.get('line_description') or orig_no}",
                to_decimal(ol.get('credit')).quantize(Q4, rounding=ROUND_HALF_UP),
                to_decimal(ol.get('debit')).quantize(Q4, rounding=ROUND_HALF_UP),
                to_decimal(ol.get('credit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
                to_decimal(ol.get('debit_base')).quantize(Q4, rounding=ROUND_HALF_UP),
            )
            for ol in orig_lines
        ]
        insert_sorted_journal_lines(cur, rev_id, rev_lines)

    cur.execute(
        "UPDATE journal_entries SET status = 'Reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;",
        (f" | [ملغى بقيد عكسي {rev_no}]", orig_id)
    )
    return rev_no


def reverse_journals_by_ref(cur, ref_id, ref_type=None, rev_ref_type='Reversal', desc_prefix='قيد عكسي', user_id=None):
    """عكس جميع القيود المرتبطة بمرجع معيّن وفق معايير IFRS دون حذف مادي"""
    if ref_type:
        cur.execute("SELECT * FROM journal_entries WHERE ref_type = %s AND ref_id = %s FOR UPDATE;", (ref_type, ref_id))
    else:
        cur.execute("SELECT * FROM journal_entries WHERE ref_id = %s FOR UPDATE;", (ref_id,))
    rows = cur.fetchall() or []
    return [reverse_journal_row(cur, row, rev_ref_type, ref_id, desc_prefix, user_id=user_id) for row in rows]


def sync_or_repost_receipt_journal(cur, jv_id, jv_no, p_date, desc, jv_lines, pay_id, curr, rate_dec, notes, user_id, cash_acc, tgt_acc, amt_dec, base_dec):
    """مزامنة قيد سند القبض: تعديل المسودة فقط، أما المرحّل فيُعكس ويُرحّل قيد بديل متوازن"""
    cur.execute("SELECT * FROM journal_entries WHERE id = %s LIMIT 1 FOR UPDATE;", (jv_id,))
    ex = cur.fetchone()
    if ex:
        st = str(ex.get('status') or '').strip()
        if st == 'Posted':
            same_amt = to_decimal(ex.get('base_amount')).quantize(Q4, rounding=ROUND_HALF_UP) == base_dec.quantize(Q4, rounding=ROUND_HALF_UP)
            if same_amt and ex.get('debit_account_id') == cash_acc and ex.get('credit_account_id') == tgt_acc:
                return ex['id']
            reverse_journal_row(cur, ex, 'Receipt_Reversal', pay_id, f"عكس تعديل سند قبض {pay_id}", user_id=user_id)
            new_id = generate_id("JV")
            return post_journal_entry(cur, entry_id=new_id, entry_no=jv_no, entry_date=p_date, description=desc,
                lines=jv_lines, ref_type='Receipt', ref_id=pay_id, currency=curr, exchange_rate=rate_dec,
                notes=notes, created_by=user_id, debit_account_id=cash_acc, credit_account_id=tgt_acc, amount=amt_dec, base_amount=base_dec)
        if st == 'Draft':
            validate_balanced_journal_lines(jv_lines, jv_no)
            cur.execute("""UPDATE journal_entries SET entry_no = %s, amount = %s, total_amount = %s, base_amount = %s,
                debit_account_id = %s, credit_account_id = %s, currency = %s, notes = %s WHERE id = %s;""",
                (jv_no, amt_dec, amt_dec, base_dec, cash_acc, tgt_acc, curr, notes, jv_id))
            cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (jv_id,))
            insert_sorted_journal_lines(cur, jv_id, jv_lines)
            return jv_id
        jv_id = generate_id("JV")
    return post_journal_entry(cur, entry_id=jv_id, entry_no=jv_no, entry_date=p_date, description=desc,
        lines=jv_lines, ref_type='Receipt', ref_id=pay_id, currency=curr, exchange_rate=rate_dec,
        notes=notes, created_by=user_id, debit_account_id=cash_acc, credit_account_id=tgt_acc, amount=amt_dec, base_amount=base_dec)


def assert_employee_deletable(cur, emp_id):
    """حظر الحذف المادي للموظف المرتبط برواتب مصروفة أو سلف أو أجور قطع مصروفة (IFRS)"""
    cur.execute("SELECT COUNT(*) AS c FROM payroll WHERE employee_id = %s AND (COALESCE(status, '') LIKE '%%تم الصرف%%' OR payment_date IS NOT NULL);", (emp_id,))
    paid_pr = (cur.fetchone() or {}).get('c', 0)
    cur.execute("SELECT COUNT(*) AS c FROM employee_advances WHERE employee_id = %s;", (emp_id,))
    adv_cnt = (cur.fetchone() or {}).get('c', 0)
    if paid_pr > 0 or adv_cnt > 0:
        raise ValueError("حظر حوكمة (IFRS): لا يمكن حذف موظف مرتبط برواتب مصروفة أو سلف مالية؛ يرجى إيقاف الموظف مؤقتاً بدلاً من حذفه.")
