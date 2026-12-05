# services/pg/pg_reconciliations.py
# Cash & Bank Reconciliation Engine (Decimal 0.0001, Base Currency, Posted/Reversed GL)

import logging
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency

logger = logging.getLogger("LittlePrincesses_PG_Reconciliations")


def get_reconciliations_pg(params=None):
    """مطابقة وتسوية أرصدة الصناديق والبنوك التفصيلية بين دليل الحسابات ودفتر الأستاذ بالعملة الأساسية"""
    with get_db_cursor(commit=False) as cur:
        base_curr = resolve_base_currency(cur)
        cur.execute("""
            SELECT
                coa.id, coa.account_code as code, coa.account_name as name,
                coa.currency,
                COALESCE(coa.opening_balance, 0.0000) as opening_balance,
                COALESCE(coa.current_balance, 0.0000) as current_balance,
                COALESCE(SUM(l.debit_base), 0.0000) as total_debit,
                COALESCE(SUM(l.credit_base), 0.0000) as total_credit,
                COALESCE(coa.opening_balance, 0.0000) + COALESCE(SUM(l.debit_base - l.credit_base), 0.0000) as ledger_balance
            FROM chart_of_accounts coa
            LEFT JOIN (
                journal_entry_lines l
                JOIN journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                 AND j.status IN ('Posted', 'Reversed')
            ) ON l.account_id = coa.id
            WHERE coa.is_active = TRUE
              AND (coa.is_group = FALSE OR coa.is_group IS NULL)
              AND (
                coa.account_category ILIKE '%%Cash%%'
                OR coa.account_category ILIKE '%%Bank%%'
                OR coa.account_code LIKE '101%%'
                OR coa.account_code LIKE '102%%'
              )
            GROUP BY coa.id, coa.account_code, coa.account_name, coa.currency, coa.opening_balance, coa.current_balance
            ORDER BY coa.account_code ASC;
        """)
        rows = cur.fetchall() or []

    out_rows = []
    tot_chart = tot_ledger = tot_diff = DEC_0

    for r in rows:
        cb, lb = to_dec(r.get('current_balance')), to_dec(r.get('ledger_balance'))
        deb, crd = to_dec(r.get('total_debit')), to_dec(r.get('total_credit'))
        diff = to_dec(cb - lb)
        matched = diff == DEC_0
        tot_chart = to_dec(tot_chart + cb)
        tot_ledger = to_dec(tot_ledger + lb)
        tot_diff = to_dec(tot_diff + diff)

        out_rows.append({
            'id': r.get('id'),
            'code': clean_str(r.get('code')),
            'name': clean_str(r.get('name')),
            'currency': clean_str(r.get('currency')) or base_curr,
            'chart_balance': float(cb), 'current_balance': float(cb),
            'total_debit': float(deb), 'total_credit': float(crd),
            'ledger_balance': float(lb), 'closingLedgerTarget': float(lb),
            'chartBalanceTarget': float(cb),
            'diff': float(diff), 'is_matched': matched, 'isMatched': matched,
        })

    return {
        'rows': out_rows, 'accounts': out_rows,
        'total_chart_balance': float(tot_chart),
        'total_ledger_balance': float(tot_ledger),
        'total_diff': float(tot_diff),
        'is_balanced': tot_diff == DEC_0 and all(x['is_matched'] for x in out_rows),
        'count': len(out_rows),
    }
