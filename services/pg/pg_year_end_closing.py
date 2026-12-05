# services/pg/pg_year_end_closing.py
# Atomic IFRS Year-End Closing Engine (Zeroes 4xx/5xx -> Retained Earnings & Locks Fiscal Year)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open


def _resolve_retained_earnings_account(cur, base_curr):
    cur.execute("""
        SELECT id FROM public.chart_of_accounts
        WHERE is_postable = TRUE AND is_active = TRUE
          AND (
            account_category ILIKE 'Retained_Earnings'
            OR account_name ILIKE '%%محتجزة%%'
            OR account_name ILIKE '%%مرحلة%%'
            OR account_name ILIKE '%%retained%%'
          )
        ORDER BY level DESC, account_code ASC
        LIMIT 1;
    """)
    row = cur.fetchone()
    if not row:
        raise ValueError("تعذر العثور على حساب الأرباح المحتجزة/المرحلة (Retained Earnings) في شجرة الحسابات")
    return resolve_leaf_account(cur, row['id'], base_curr)


def close_fiscal_year_atomic(payload):
    """إقفال السنة المالية ذرياً: تصفير الإيرادات والمصروفات، ترحيل صافي الربح للأرباح المحتجزة، وقفل فترات السنة"""
    data = payload.get('data') or payload
    try:
        fy = int(data.get('fiscal_year') or data.get('year'))
    except Exception:
        raise ValueError("السنة المالية (fiscal_year) مطلوبة بصيغة رقمية مثل 2026")
    if fy < 2000 or fy > 2100:
        raise ValueError(f"سنة مالية غير صالحة: {fy}")

    start_date = f"{fy:04d}-01-01"
    closing_date = clean_str(data.get('closing_date')) or f"{fy:04d}-12-31"
    lock_periods = bool(data.get('lock_periods', True))
    notes = clean_str(data.get('notes') or f"قيد إقفال السنة المالية {fy} وترحيل صافي النتيجة للأرباح المحتجزة")
    raw_uid = clean_str(data.get('user_id') or data.get('created_by') or '')
    ref_id = f"FY-{fy:04d}"

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, closing_date)
        active_user = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)

        cur.execute("""
            SELECT id, entry_no FROM public.journal_entries
            WHERE ref_type = 'YearEndClosing' AND ref_id = %s AND status IN ('Posted', 'Reversed')
            LIMIT 1;
        """, (ref_id,))
        ex = cur.fetchone()
        if ex:
            raise ValueError(f"السنة المالية ({fy}) مقفلة مسبقاً بالقيد رقم ({ex['entry_no']}) ولا يمكن تكرار الإقفال")

        re_acc = _resolve_retained_earnings_account(cur, base_curr)

        cur.execute("""
            SELECT a.id, a.account_code, a.account_name, a.account_type,
                   COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) AS net_dr_cr
            FROM public.chart_of_accounts a
            JOIN public.journal_entry_lines l ON l.account_id = a.id
            JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
            WHERE (a.is_group = FALSE OR a.is_group IS NULL)
              AND (
                a.account_code LIKE '4%%' OR a.account_code LIKE '5%%'
                OR a.account_type IN ('إيرادات', 'Revenue', 'مصروفات', 'Expenses', 'تكلفة المبيعات', 'COGS')
              )
              AND j.status IN ('Posted', 'Reversed')
              AND j.entry_date::date >= %s::date
              AND j.entry_date::date <= %s::date
            GROUP BY a.id, a.account_code, a.account_name, a.account_type
            HAVING COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) <> 0
            ORDER BY a.account_code ASC;
        """, (start_date, closing_date))
        temp_rows = cur.fetchall() or []
        if not temp_rows:
            raise ValueError(f"لا توجد أرصدة إيرادات أو مصروفات مفتوحة لإقفال السنة المالية {fy}")

        lines = []
        sum_dr = sum_cr = DEC_0
        for r in temp_rows:
            net_v = to_dec(r['net_dr_cr'])
            if net_v < DEC_0:
                amt = to_dec(abs(net_v))
                lines.append((r['id'], f"إقفال حساب {r['account_code']} - {r['account_name']} ({ref_id})", amt, DEC_0, amt, DEC_0, None))
                sum_dr = to_dec(sum_dr + amt)
            elif net_v > DEC_0:
                lines.append((r['id'], f"إقفال حساب {r['account_code']} - {r['account_name']} ({ref_id})", DEC_0, net_v, DEC_0, net_v, None))
                sum_cr = to_dec(sum_cr + net_v)

        net_profit = to_dec(sum_dr - sum_cr)
        if net_profit > DEC_0:
            lines.append((re_acc, f"ترحيل صافي ربح السنة المالية {fy} إلى الأرباح المحتجزة", DEC_0, net_profit, DEC_0, net_profit, None))
            sum_cr = to_dec(sum_cr + net_profit)
        elif net_profit < DEC_0:
            loss_amt = to_dec(abs(net_profit))
            lines.append((re_acc, f"ترحيل صافي خسارة السنة المالية {fy} إلى الأرباح المحتجزة", loss_amt, DEC_0, loss_amt, DEC_0, None))
            sum_dr = to_dec(sum_dr + loss_amt)

        assert sum_dr == sum_cr and sum_dr > DEC_0, f"Unbalanced closing entry: {sum_dr} != {sum_cr}"

        jv_id = generate_id("JV")
        jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
        hdr_dr = next(ln[0] for ln in lines if ln[4] > DEC_0)
        hdr_cr = next(ln[0] for ln in lines if ln[5] > DEC_0)

        cur.execute("""
            INSERT INTO public.journal_entries (
                id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'YearEndClosing', %s, %s, %s, 'Posted', %s, %s);
        """, (jv_id, jv_no, closing_date, f"قيد إقفال السنة المالية {fy}", hdr_dr, hdr_cr, sum_dr, sum_dr, sum_dr, ref_id, base_curr, Decimal('1.0000'), notes, active_user))

        insert_sorted_journal_lines(cur, jv_id, lines)
        refresh_chart_balances_atomic(cur)

        locked_cnt = 0
        if lock_periods:
            cur.execute("""
                UPDATE public.fiscal_periods
                SET is_locked = TRUE, locked_by = %s, locked_at = CURRENT_TIMESTAMP,
                    notes = COALESCE(notes || ' | ', '') || %s
                WHERE period_key LIKE %s;
            """, (active_user, f"إقفال سنوي {ref_id} ({jv_no})", f"{fy:04d}-%"))
            locked_cnt = cur.rowcount

        log_audit_event(
            'FISCAL_YEAR', ref_id, 'YEAR_END_CLOSE',
            new_values={'fiscal_year': fy, 'closing_entry_no': jv_no, 'net_profit': str(net_profit), 'retained_earnings': re_acc, 'locked_periods': locked_cnt},
            user_id=active_user, document_no=jv_no, details=f"إقفال السنة المالية {fy} بربح/خسارة صافية {net_profit}", cur=cur
        )
        return {
            'success': True,
            'fiscal_year': fy,
            'closing_entry_id': jv_id,
            'closing_entry_no': jv_no,
            'closing_date': closing_date,
            'net_profit': net_profit,
            'retained_earnings_account': re_acc,
            'closed_accounts_count': len(temp_rows),
            'locked_periods_count': locked_cnt,
        }
