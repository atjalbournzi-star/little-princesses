# services/pg/pg_journal.py
# Journal entries management with Decimal (0.0001), Cost Centers, IFRS Immutability & Reversal

import json
import logging
from decimal import Decimal
from .db_pool import get_db_cursor, execute_query, clean_num, clean_str, today_str
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_exchange_rate
from .coa_guards import assert_postable_account
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_Journal")


def _resolve_cost_center(cur, raw_cc):
    cc = clean_str(raw_cc)
    if not cc:
        return None
    cur.execute("SELECT id FROM public.cost_centers WHERE (id = %s OR UPPER(code) = UPPER(%s) OR name = %s) AND is_active = TRUE LIMIT 1;", (cc, cc, cc))
    row = cur.fetchone()
    if not row:
        raise ValueError(f"مركز التكلفة غير موجود أو غير نشط: {cc}")
    return row['id']


def get_journal_entries(params=None):
    params = params or {}
    try: limit = min(max(int(params.get('limit') or 500), 1), 2000)
    except Exception: limit = 500
    try: offset = max(int(params.get('offset') or 0), 0)
    except Exception: offset = 0
    where_parts, sql_params = [], []
    if params.get('start_date'): where_parts.append("j.entry_date::date >= %s::date"); sql_params.append(clean_str(params.get('start_date')))
    if params.get('end_date'): where_parts.append("j.entry_date::date <= %s::date"); sql_params.append(clean_str(params.get('end_date')))
    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
    sql_params.extend([limit, offset])
    query = f"""
        SELECT j.id, j.entry_no, j.entry_date, j.description, j.debit_account_id,
               j.credit_account_id, j.amount, j.total_amount, j.base_amount, j.ref_type,
               j.ref_id, j.currency, j.exchange_rate, j.status, j.notes, j.created_by,
               j.created_at, j.reversed_entry_id,
               COALESCE(json_agg(json_build_object(
                   'id', l.id, 'entry_id', l.entry_id, 'account_id', l.account_id,
                   'line_description', l.line_description, 'debit', COALESCE(l.debit, 0.0),
                   'credit', COALESCE(l.credit, 0.0), 'debit_base', COALESCE(l.debit_base, 0.0),
                   'credit_base', COALESCE(l.credit_base, 0.0), 'cost_center_id', l.cost_center_id
               ) ORDER BY l.id ASC) FILTER (WHERE l.id IS NOT NULL), '[]'::json) AS lines
        FROM journal_entries j
        LEFT JOIN journal_entry_lines l ON l.entry_id = j.id
        {where_sql}
        GROUP BY j.id, j.entry_no, j.entry_date, j.description, j.debit_account_id,
                 j.credit_account_id, j.amount, j.total_amount, j.base_amount, j.ref_type,
                 j.ref_id, j.currency, j.exchange_rate, j.status, j.notes, j.created_by,
                 j.created_at, j.reversed_entry_id
        ORDER BY j.created_at DESC
        LIMIT %s OFFSET %s;
    """
    rows = execute_query(query, params=tuple(sql_params), fetch_all=True) or []
    for r in rows:
        if r.get('created_at'): r['created_at'] = str(r['created_at'])
        if r.get('entry_date'): r['entry_date'] = str(r['entry_date'])
        r['date'], r['statement'] = r.get('entry_date'), r.get('description')
        r['debit'], r['credit'] = r.get('debit_account_id'), r.get('credit_account_id')
        r['exchange_rate'] = clean_num(r.get('exchange_rate'), 1.0)
        r['party_id'], r['party_type'] = r.get('ref_id') or '', r.get('ref_type') or ''
        r['link_subparty'], r['general_notes'] = bool(r.get('ref_id')), r.get('notes') or ''
        entry_lines = r.get('lines') or []
        if isinstance(entry_lines, str):
            try: entry_lines = json.loads(entry_lines)
            except Exception: entry_lines = []
        r['lines'] = entry_lines
    return rows


def add_journal_entry(payload):
    data = payload.get('data') or payload
    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')
    j_id = clean_str(data.get('id') or data.get('entry_id'))
    j_no = clean_str(data.get('entry_no'))
    j_date = clean_str(data.get('date') or data.get('entry_date')) or today_str()
    desc = clean_str(data.get('description') or data.get('statement') or data.get('notes') or 'قيد محاسبي')
    amt_dec = to_dec(data.get('amount') or data.get('total_amount') or 0)
    curr = clean_str(data.get('currency') or '')
    rate_in = clean_num(data.get('exchange_rate') or 1.0)
    base_in = to_dec(data.get('base_amount') or 0)
    ref_type = clean_str(data.get('ref_type') or data.get('party_type') or 'Manual')
    ref_id = clean_str(data.get('ref_id') or data.get('party_id') or '')
    notes = clean_str(data.get('notes') or data.get('general_notes') or '')
    hdr_cc_raw = clean_str(data.get('cost_center_id') or data.get('cost_center') or '')

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, j_date)
        base_curr = resolve_base_currency(cur)
        curr = curr or base_curr
        resolved_user = resolve_active_user_id(cur, raw_uid)
        rate_dec = to_dec(resolve_exchange_rate(cur, curr, rate_in), DEC_6)
        hdr_cc = _resolve_cost_center(cur, hdr_cc_raw)

        lines_data = data.get('lines')
        parsed_lines = []
        if isinstance(lines_data, list) and len(lines_data) > 0:
            tot_deb, tot_crd, tot_deb_b, tot_crd_b = DEC_0, DEC_0, DEC_0, DEC_0
            for ln in lines_data:
                d_val, c_val = to_dec(ln.get('debit')), to_dec(ln.get('credit'))
                if d_val < DEC_0 or c_val < DEC_0 or (d_val > DEC_0 and c_val > DEC_0):
                    raise ValueError("خطأ محاسبي: لا يمكن أن يكون السطر سالباً أو مديناً ودائناً في آنٍ واحد")
                if d_val == DEC_0 and c_val == DEC_0:
                    continue
                raw_acc = ln.get('account_id') or ln.get('account_code') or ln.get('code')
                if not raw_acc:
                    raise ValueError("يرجى تحديد حساب لكل سطر مالي")
                l_acc = assert_postable_account(cur, raw_acc, curr)
                l_cc = _resolve_cost_center(cur, ln.get('cost_center_id') or ln.get('cost_center')) or hdr_cc
                d_base = to_dec(ln.get('debit_base')) if to_dec(ln.get('debit_base')) > DEC_0 else to_dec(d_val * rate_dec)
                c_base = to_dec(ln.get('credit_base')) if to_dec(ln.get('credit_base')) > DEC_0 else to_dec(c_val * rate_dec)
                tot_deb, tot_crd = to_dec(tot_deb + d_val), to_dec(tot_crd + c_val)
                tot_deb_b, tot_crd_b = to_dec(tot_deb_b + d_base), to_dec(tot_crd_b + c_base)
                parsed_lines.append((l_acc, clean_str(ln.get('line_description') or ln.get('description') or desc), d_val, c_val, d_base, c_base, l_cc))
            if len(parsed_lines) < 2 or tot_deb <= DEC_0 or tot_deb != tot_crd or tot_deb_b != tot_crd_b:
                raise ValueError("القيد غير متوازن! يجب أن يحتوي القيد على سطرين على الأقل وأن يتساوى مجموع المدين والدائن (> 0)")
            if amt_dec <= DEC_0:
                amt_dec = tot_deb
            base_dec = tot_deb_b
        else:
            if amt_dec <= DEC_0:
                raise ValueError("مبلغ القيد المحاسبي يجب أن يكون أكبر من الصفر")
            base_dec = base_in if (base_in > DEC_0 and (curr == base_curr or base_in != amt_dec)) else to_dec(amt_dec * rate_dec)

        existing_j = None
        if j_id or j_no:
            cur.execute("SELECT id, entry_no, status FROM journal_entries WHERE id = %s OR entry_no = %s LIMIT 1 FOR UPDATE;", (j_id or '', j_no or ''))
            existing_j = cur.fetchone()
        if existing_j:
            if str(existing_j.get('status') or '') in ('Posted', 'Reversed'):
                raise ValueError(f"مخالفة معايير المحاسبة (IFRS): القيد المرحّل ({existing_j.get('entry_no')}) مقفل ضد التعديل المباشر؛ استخدم القيد العكسي.")
            j_id, j_no = existing_j['id'], existing_j.get('entry_no') or j_no
        else:
            j_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            j_id = j_no

        first_deb = next((p[0] for p in parsed_lines if p[2] > DEC_0), None)
        first_crd = next((p[0] for p in parsed_lines if p[3] > DEC_0), None)
        deb_acc = assert_postable_account(cur, data.get('debit_account_id') or data.get('debit') or data.get('debit_code') or first_deb, curr, first_deb)
        crd_acc = assert_postable_account(cur, data.get('credit_account_id') or data.get('credit') or data.get('credit_code') or first_crd, curr, first_crd)
        if not deb_acc or not crd_acc:
            raise ValueError("يرجى تحديد حسابات صحيحة للطرف المدين والطرف الدائن")

        cur.execute("""
            INSERT INTO journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Posted', %s, %s)
            ON CONFLICT (tenant_id, entry_no) DO UPDATE SET
                description = EXCLUDED.description, amount = EXCLUDED.amount, total_amount = EXCLUDED.total_amount,
                base_amount = EXCLUDED.base_amount, debit_account_id = EXCLUDED.debit_account_id, credit_account_id = EXCLUDED.credit_account_id,
                currency = EXCLUDED.currency, exchange_rate = EXCLUDED.exchange_rate, notes = EXCLUDED.notes,
                status = 'Posted', created_by = COALESCE(journal_entries.created_by, EXCLUDED.created_by)
            RETURNING *;
        """, (j_id, j_no, j_date, desc, deb_acc, crd_acc, amt_dec, amt_dec, base_dec, ref_type, ref_id, curr, rate_dec, notes, resolved_user))
        res = dict(cur.fetchone())

        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (res['id'],))
        if parsed_lines:
            insert_sorted_journal_lines(cur, res['id'], parsed_lines)
        else:
            insert_sorted_journal_lines(cur, res['id'], [
                (deb_acc, f"مدين - {desc}", amt_dec, DEC_0, base_dec, DEC_0, hdr_cc),
                (crd_acc, f"دائن - {desc}", DEC_0, amt_dec, DEC_0, base_dec, hdr_cc),
            ])

        refresh_chart_balances_atomic(cur)
        log_audit_event('journal_entries', res['id'], 'UPDATE' if existing_j else 'INSERT', new_values={'entry_no': j_no, 'amount': str(amt_dec), 'currency': curr, 'debit': deb_acc, 'credit': crd_acc}, user_id=resolved_user, document_no=j_no, details=f"قيد محاسبي {j_no}: {desc}", cur=cur)
        res['entry_no'] = j_no
        if res.get('created_at'): res['created_at'] = str(res['created_at'])
        return res


def delete_journal_entry(payload):
    data = payload.get('data') or payload
    t_id = clean_str(data.get('id') or data.get('entry_no') or data.get('ref_id'))
    if not t_id: return {"deleted": False, "success": False, "error": "معرف القيد مطلوب"}
    with get_db_cursor(commit=True) as cur:
        u_id = resolve_active_user_id(cur, clean_str(data.get('user_id') or data.get('deleted_by') or ''))
        cur.execute("SELECT id, entry_no, entry_date, status FROM journal_entries WHERE id = %s OR entry_no = %s OR ref_id = %s LIMIT 1 FOR UPDATE;", (t_id, t_id, t_id))
        row = cur.fetchone()
        if not row: return {"deleted": False, "success": False, "error": "القيد المحاسبي غير موجود"}
        assert_period_open(cur, row.get('entry_date'))
        if str(row.get('status') or '') in ('Posted', 'Reversed'):
            raise ValueError("مخالفة معايير المحاسبة (IFRS): لا يمكن حذف قيد مرحّل أو معكوس؛ يرجى إنشاء قيد عكسي بدلاً من الحذف.")
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s OR entry_id = %s;", (row['id'], row['entry_no']))
        cur.execute("DELETE FROM journal_entries WHERE id = %s;", (row['id'],))
        refresh_chart_balances_atomic(cur)
        log_audit_event('journal_entries', row['id'], 'DELETE', user_id=u_id, document_no=row['entry_no'], details="حذف مسودة قيد يومية", cur=cur)
    return {"deleted": True, "success": True}


from .pg_ifrs_reversal import reverse_journal_entry  # noqa: E402,F401
