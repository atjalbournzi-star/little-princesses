# services/pg/pg_ifrs_reversal.py
# Centralized IFRS journal reversal (linked via reversed_entry_id + cost_center_id), receipt sync & employee guard

import uuid
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_6, to_dec, resolve_base_currency
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .domain_predicates import is_posted_status, is_reversed_status
from services.security import assert_period_open


def reverse_journal_row(cur, orig_jv, rev_ref_type, ref_id, desc_prefix, user_id=None, rev_date=None):
    """عكس قيد يومية مرحّل بقيد عكسي متوازن بدقة Decimal مع ربط reversed_entry_id ومراكز التكلفة"""
    if not orig_jv:
        return None
    status = str(orig_jv.get('status') or '').strip()
    if status == 'Reversed':
        return None
    orig_id = orig_jv['id']
    orig_no = clean_str(orig_jv.get('entry_no') or orig_id)
    eff_rev_date = clean_str(rev_date) or today_str()

    if status != 'Posted':
        assert_period_open(cur, orig_jv.get('entry_date'))
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (orig_id, orig_no))
        cur.execute("DELETE FROM journal_entries WHERE id = %s;", (orig_id,))
        return None

    assert_period_open(cur, eff_rev_date)
    cur.execute("SELECT id FROM journal_entries WHERE reversed_entry_id = %s AND status IN ('Posted', 'Reversed') LIMIT 1;", (orig_id,))
    if cur.fetchone():
        raise ValueError(f"القيد المحاسبي ({orig_no}) معكوس مسبقاً ولا يمكن تكرار العكس")

    cur.execute("SELECT * FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s ORDER BY id ASC;", (orig_id, orig_no))
    orig_lines = cur.fetchall() or []
    rev_no = f"REV-{orig_no}"
    cur.execute("SELECT 1 FROM journal_entries WHERE entry_no = %s LIMIT 1;", (rev_no,))
    if cur.fetchone():
        rev_no = f"REV-{orig_no}-{uuid.uuid4().hex[:4].upper()}"

    desc = f"{desc_prefix} ({orig_no})"
    curr = clean_str(orig_jv.get('currency')) or resolve_base_currency(cur)
    if orig_lines:
        rev_id = generate_id("JV")
        cur.execute("""
            INSERT INTO journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate,
                status, notes, created_by, reversed_entry_id
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Posted', %s, %s, %s);
        """, (
            rev_id, rev_no, eff_rev_date, desc,
            orig_jv.get('credit_account_id'), orig_jv.get('debit_account_id'),
            to_dec(orig_jv.get('amount')), to_dec(orig_jv.get('total_amount')),
            to_dec(orig_jv.get('base_amount')), rev_ref_type, ref_id,
            curr, to_dec(orig_jv.get('exchange_rate') or Decimal('1'), DEC_6),
            desc, user_id, orig_id
        ))
        rev_lines = [
            (
                ol.get('account_id'),
                f"عكس - {ol.get('line_description') or orig_no}",
                to_dec(ol.get('credit')),
                to_dec(ol.get('debit')),
                to_dec(ol.get('credit_base')),
                to_dec(ol.get('debit_base')),
                ol.get('cost_center_id'),
            )
            for ol in orig_lines
        ]
        insert_sorted_journal_lines(cur, rev_id, rev_lines)

    cur.execute(
        "UPDATE journal_entries SET status = 'Reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;",
        (f" | [ملغى بقيد عكسي {rev_no}]", orig_id)
    )
    return rev_no


def reverse_journal_entry(payload):
    """عكس قيد يومية مرحّل بمرجع صريح (reversed_entry_id) وسبب إلزامي وفق معايير IFRS"""
    data = payload.get('data') or payload
    target = clean_str(data.get('id') or data.get('entry_id') or data.get('entry_no'))
    reason = clean_str(data.get('reason') or data.get('notes') or '')
    rev_date = clean_str(data.get('reversal_date') or data.get('date')) or today_str()
    raw_uid = clean_str(data.get('user_id') or data.get('created_by') or '')
    if not target:
        raise ValueError("معرّف أو رقم القيد المحاسبي مطلوب للعكس")
    if not reason:
        raise ValueError("سبب عكس القيد المحاسبي إلزامي لتوثيق القيد العكسي")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, rev_date)
        active_user = resolve_active_user_id(cur, raw_uid)
        cur.execute("SELECT * FROM journal_entries WHERE id = %s OR entry_no = %s LIMIT 1 FOR UPDATE;", (target, target))
        orig = cur.fetchone()
        if not orig:
            raise ValueError(f"القيد المحاسبي غير موجود: {target}")
        if is_reversed_status(orig):
            raise ValueError(f"القيد المحاسبي ({orig.get('entry_no')}) معكوس مسبقاً ولا يمكن تكرار العكس")
        if not is_posted_status(orig):
            raise ValueError(f"لا يمكن عكس قيد غير مرحّل ({orig.get('entry_no')})")

        rev_no = reverse_journal_row(
            cur, orig, 'JournalReversal', orig['id'],
            f"قيد عكسي - {reason}", user_id=active_user, rev_date=rev_date
        )
        refresh_chart_balances_atomic(cur)
        log_audit_event(
            'journal_entries', orig['id'], 'REVERSE_JV',
            new_values={'orig_entry_no': orig['entry_no'], 'reversal_entry_no': rev_no, 'reason': reason},
            user_id=active_user, document_no=rev_no, details=f"عكس قيد {orig['entry_no']} -> {rev_no}: {reason}", cur=cur
        )
        return {
            'success': True,
            'orig_entry_id': orig['id'],
            'orig_entry_no': orig['entry_no'],
            'reversal_entry_no': rev_no,
            'reversal_date': rev_date,
            'reason': reason,
        }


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
    from erp_core.accounting.posting_contract import post_journal_entry, validate_balanced_journal_lines
    cur.execute("SELECT * FROM journal_entries WHERE id = %s LIMIT 1 FOR UPDATE;", (jv_id,))
    ex = cur.fetchone()
    if ex:
        st = str(ex.get('status') or '').strip()
        if st == 'Posted':
            same_amt = to_dec(ex.get('base_amount')) == to_dec(base_dec)
            if same_amt and ex.get('debit_account_id') == cash_acc and ex.get('credit_account_id') == tgt_acc:
                return ex['id']
            reverse_journal_row(cur, ex, 'Receipt_Reversal', pay_id, f"عكس تعديل سند قبض {pay_id}", user_id=user_id, rev_date=p_date)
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
    cur.execute("SELECT COUNT(*) AS c FROM piece_rate_logs WHERE worker_id = %s;", (emp_id,))
    prl_cnt = (cur.fetchone() or {}).get('c', 0)
    cur.execute("SELECT COUNT(*) AS c FROM tailor_commissions WHERE employee_id = %s;", (emp_id,))
    comm_cnt = (cur.fetchone() or {}).get('c', 0)
    if paid_pr > 0 or adv_cnt > 0 or prl_cnt > 0 or comm_cnt > 0:
        raise ValueError("حظر حوكمة (IFRS): لا يمكن حذف موظف مرتبط برواتب مصروفة أو سلف أو سجلات أجور قطع؛ يرجى إيقاف الموظف مؤقتاً بدلاً من حذفه.")


def assert_customer_deletable(cur, cust_id):
    """حظر الحذف المادي للعميل المرتبط بطلبات أو سندات أو أرصدة أو أوامر تشغيل أو شكاوى (IFRS)"""
    if not cust_id or cust_id == 'CUST-GENERAL':
        raise ValueError("لا يمكن حذف العميل الافتراضي للنظام")
    cur.execute("SELECT id, name, COALESCE(current_balance, 0) AS bal FROM customers WHERE id = %s FOR UPDATE;", (cust_id,))
    row = cur.fetchone()
    if not row:
        raise ValueError(f"العميل غير موجود: {cust_id}")
    if to_dec(row.get('bal')) != Decimal('0.0000'):
        raise ValueError("لا يمكن حذف العميل لوجود رصيد مالي قائم عليه؛ يرجى تسوية الرصيد أو أرشفة العميل.")
    for sql in (
        "SELECT COUNT(*) AS c FROM orders WHERE customer_id = %s;",
        "SELECT COUNT(*) AS c FROM payments WHERE customer_id = %s;",
        "SELECT COUNT(*) AS c FROM production_orders WHERE customer_id = %s;",
        "SELECT COUNT(*) AS c FROM quality_complaints WHERE customer_id = %s;",
        "SELECT COUNT(*) AS c FROM quality_returns WHERE customer_id = %s;",
        "SELECT COUNT(*) AS c FROM quality_feedback WHERE customer_id = %s;",
    ):
        cur.execute(sql, (cust_id,))
        if int((cur.fetchone() or {}).get('c') or 0) > 0:
            raise ValueError("لا يمكن حذف العميل لوجود طلبات تجارية أو سندات مالية أو سجلات مرتبطة به؛ يرجى أرشفة العميل بدلاً من حذفه.")
