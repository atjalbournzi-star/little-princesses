# services/pg/pg_cash_flow.py
# IAS 7 Direct-Method Cash Flow Statement Engine (Decimal 0.0001, Zero-Diff BS Reconciliation)

from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency


def _classify_counterpart(row):
    cat = str(row.get('account_category') or '').lower()
    atype = str(row.get('account_type') or '').lower()
    name = str(row.get('account_name') or '').lower()
    code = str(row.get('account_code') or '')
    if 'fixed' in cat or 'depreciat' in cat or 'أصول ثابتة' in name or 'ثابت' in name or code.startswith('106') or code == '108' or code.startswith('12'):
        return 'investing'
    if 'ملكية' in atype or 'equity' in atype or 'capital' in cat or 'retained' in cat or code.startswith('3'):
        return 'financing'
    return 'operating'


def get_cash_flow_statement_pg(params=None):
    """قائمة التدفقات النقدية بالطريقة المباشرة (IAS 7) ومطابقتها التامة مع نقدية الميزانية العمومية"""
    params = params or {}
    start = clean_str(params.get('start_date') or params.get('start') or '') or None
    end = clean_str(params.get('end_date') or params.get('end') or '') or None

    with get_db_cursor(commit=False) as cur:
        base_curr = resolve_base_currency(cur)
        cur.execute("""
            SELECT id, account_code, account_name, COALESCE(opening_balance, 0.0000) AS opening_balance
            FROM public.chart_of_accounts
            WHERE (is_group = FALSE OR is_group IS NULL)
              AND (
                account_category ILIKE '%%Cash%%'
                OR account_category ILIKE '%%Bank%%'
                OR account_code LIKE '101%%'
                OR account_code LIKE '102%%'
              )
            ORDER BY account_code ASC;
        """)
        cash_accs = [dict(r) for r in (cur.fetchall() or [])]
        cash_ids = {r['id'] for r in cash_accs}
        opening_cash = sum((to_dec(r['opening_balance']) for r in cash_accs), DEC_0)

        if cash_ids and start:
            cur.execute("""
                SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) AS prior_cash
                FROM public.journal_entry_lines l
                JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                WHERE j.status IN ('Posted', 'Reversed')
                  AND l.account_id = ANY(%s)
                  AND j.entry_date::date < %s::date;
            """, (list(cash_ids), start))
            opening_cash = to_dec(opening_cash + to_dec((cur.fetchone() or {}).get('prior_cash')))

        # Balance sheet cash as of end_date (independent verification target)
        bs_cash = sum((to_dec(r['opening_balance']) for r in cash_accs), DEC_0)
        if cash_ids:
            if end:
                cur.execute("""
                    SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) AS net_cash
                    FROM public.journal_entry_lines l
                    JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                    WHERE j.status IN ('Posted', 'Reversed')
                      AND l.account_id = ANY(%s)
                      AND j.entry_date::date <= %s::date;
                """, (list(cash_ids), end))
            else:
                cur.execute("""
                    SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) AS net_cash
                    FROM public.journal_entry_lines l
                    JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                    WHERE j.status IN ('Posted', 'Reversed')
                      AND l.account_id = ANY(%s);
                """, (list(cash_ids),))
            bs_cash = to_dec(bs_cash + to_dec((cur.fetchone() or {}).get('net_cash')))

        period_entries = {}
        if cash_ids:
            conds = ["j.status IN ('Posted', 'Reversed')"]
            q_params = [list(cash_ids)]
            if start:
                conds.append("j.entry_date::date >= %s::date")
                q_params.append(start)
            if end:
                conds.append("j.entry_date::date <= %s::date")
                q_params.append(end)

            cur.execute(f"""
                SELECT j.id AS entry_id, j.entry_no, j.entry_date::date AS entry_date,
                       j.description, j.ref_type, l.account_id, l.debit_base, l.credit_base,
                       a.account_code, a.account_name, a.account_type, a.account_category
                FROM public.journal_entries j
                JOIN public.journal_entry_lines l ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                LEFT JOIN public.chart_of_accounts a ON a.id = l.account_id
                WHERE j.id IN (
                    SELECT DISTINCT l2.entry_id
                    FROM public.journal_entry_lines l2
                    WHERE l2.account_id = ANY(%s)
                ) AND {' AND '.join(conds)}
                ORDER BY j.entry_date ASC, j.id ASC, l.id ASC;
            """, tuple(q_params))  # nosec B608
            for r in (cur.fetchall() or []):
                period_entries.setdefault(r['entry_id'], []).append(dict(r))

    sections = {'operating': [], 'investing': [], 'financing': []}
    totals = {'operating': DEC_0, 'investing': DEC_0, 'financing': DEC_0}
    internal_transfers = []

    for eid, lines in period_entries.items():
        cash_delta = sum((to_dec(ln['debit_base']) - to_dec(ln['credit_base']) for ln in lines if ln['account_id'] in cash_ids), DEC_0)
        head = lines[0]
        if cash_delta == DEC_0:
            internal_transfers.append({'entry_no': head['entry_no'], 'date': str(head['entry_date']), 'description': head['description']})
            continue

        if head.get('ref_type') in ('FixedAssetPurchase', 'FixedAssetDisposal'):
            totals['investing'] = to_dec(totals['investing'] + cash_delta)
            sections['investing'].append({'entry_no': head['entry_no'], 'date': str(head['entry_date']), 'description': head['description'], 'amount': float(cash_delta)})
            continue
        non_cash = [ln for ln in lines if ln['account_id'] not in cash_ids]
        cats = {_classify_counterpart(ln) for ln in non_cash} or {'operating'}
        if len(cats) == 1:
            sec = next(iter(cats))
            totals[sec] = to_dec(totals[sec] + cash_delta)
            sections[sec].append({'entry_no': head['entry_no'], 'date': str(head['entry_date']), 'description': head['description'], 'amount': float(cash_delta)})
        else:
            per_sec = {}
            for ln in non_cash:
                sec = _classify_counterpart(ln)
                per_sec[sec] = to_dec(per_sec.get(sec, DEC_0) + (to_dec(ln['credit_base']) - to_dec(ln['debit_base'])))
            for sec, amt in per_sec.items():
                if amt != DEC_0:
                    totals[sec] = to_dec(totals[sec] + amt)
                    sections[sec].append({'entry_no': head['entry_no'], 'date': str(head['entry_date']), 'description': head['description'], 'amount': float(amt)})

    net_cash_flow = to_dec(totals['operating'] + totals['investing'] + totals['financing'])
    closing_cash = to_dec(opening_cash + net_cash_flow)
    diff = to_dec(abs(closing_cash - bs_cash))

    return {
        'currency': base_curr,
        'start_date': start, 'end_date': end,
        'openingCash': float(opening_cash),
        'operatingActivities': sections['operating'],
        'netOperatingCash': float(totals['operating']),
        'investingActivities': sections['investing'],
        'netInvestingCash': float(totals['investing']),
        'financingActivities': sections['financing'],
        'netFinancingCash': float(totals['financing']),
        'internalTransfersCount': len(internal_transfers),
        'netCashFlow': float(net_cash_flow),
        'closingCash': float(closing_cash),
        'balanceSheetCash': float(bs_cash),
        'diff': float(diff),
        'isReconciled': diff == DEC_0,
    }
