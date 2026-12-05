# services/pg/pg_financial_reports.py
# Single Source of Truth Balance Sheet & Trial Balance Engine (Decimal 0.0001, Strict 0.0000 Balance)

from .db_pool import execute_query, clean_str
from .decimal_math import DEC_0, to_dec
from .pg_income_statement import is_revenue_account


def get_balance_sheet_pg(params=None):
    """حساب الميزانية العمومية التراكمية كما في تاريخ النهاية وفق IAS 1 حصراً من قيود اليومية"""
    params = params or {}
    end = clean_str(params.get('end_date') or params.get('end') or '')
    date_filter = " AND j.entry_date::date <= %s::date" if end else ""
    sql_params = [end] if end else []

    query = f"""
        WITH account_movements AS (
            SELECT
                a.id, a.account_code as code, a.account_name as name,
                a.account_type, a.account_category, a.normal_balance,
                COALESCE(a.opening_balance, 0.0000) as opening,
                COALESCE(SUM(l.debit_base), 0.0000) as total_debit,
                COALESCE(SUM(l.credit_base), 0.0000) as total_credit
            FROM chart_of_accounts a
            LEFT JOIN (
                journal_entry_lines l
                JOIN journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                 AND j.status IN ('Posted', 'Reversed') {date_filter}
            ) ON (
                a.id = l.account_id
                OR a.account_code = l.account_id
                OR REPLACE(REPLACE(a.id, 'ACC-', ''), 'ACC_', '') = REPLACE(REPLACE(l.account_id, 'ACC-', ''), 'ACC_', '')
                OR a.account_code = REPLACE(REPLACE(l.account_id, 'ACC-', ''), 'ACC_', '')
            )
            WHERE a.is_group = FALSE OR a.is_group IS NULL
            GROUP BY a.id, a.account_code, a.account_name, a.account_type, a.account_category, a.normal_balance, a.opening_balance
        )
        SELECT * FROM account_movements ORDER BY code ASC;
    """
    rows = execute_query(query, params=sql_params, fetch_all=True) or []

    cur_assets, fix_assets, liab_rows, eq_rows = [], [], [], []
    tot_cur_assets = tot_fix_assets = tot_liab = tot_eq_accs = tot_rev = tot_exp = DEC_0

    for r in rows:
        code = str(r.get('code') or '')
        atype = str(r.get('account_type') or '').lower()
        cat = str(r.get('account_category') or '').lower()
        deb, crd, op = to_dec(r.get('total_debit')), to_dec(r.get('total_credit')), to_dec(r.get('opening'))

        if 'أصول' in atype or 'asset' in atype or code.startswith('1'):
            bal = to_dec(op + deb - crd)
            item = {'id': r['id'], 'code': code, 'name': r['name'], 'amount': float(bal)}
            if 'fixed' in cat or 'depreciat' in cat or code.startswith('12') or code in ('106', '108') or 'ثابت' in str(r.get('name') or ''):
                fix_assets.append(item)
                tot_fix_assets = to_dec(tot_fix_assets + bal)
            else:
                cur_assets.append(item)
                tot_cur_assets = to_dec(tot_cur_assets + bal)
        elif 'خصوم' in atype or 'التزام' in atype or 'liabilit' in atype or code.startswith('2'):
            bal = to_dec(op + crd - deb)
            liab_rows.append({'id': r['id'], 'code': code, 'name': r['name'], 'amount': float(bal)})
            tot_liab = to_dec(tot_liab + bal)
        elif 'ملكية' in atype or 'equity' in atype or code.startswith('3'):
            bal = to_dec(op + crd - deb)
            eq_rows.append({'id': r['id'], 'code': code, 'name': r['name'], 'amount': float(bal)})
            tot_eq_accs = to_dec(tot_eq_accs + bal)
        elif is_revenue_account(atype, code):
            tot_rev = to_dec(tot_rev + (crd - deb))
        elif 'مصروف' in atype or 'تكلفة' in atype or 'expens' in atype or 'cogs' in atype or code.startswith('5'):
            tot_exp = to_dec(tot_exp + (deb - crd))

    period_profit = to_dec(tot_rev - tot_exp)
    tot_assets = to_dec(tot_cur_assets + tot_fix_assets)
    tot_equity = to_dec(tot_eq_accs + period_profit)
    tot_liab_and_equity = to_dec(tot_liab + tot_equity)
    diff = to_dec(abs(tot_assets - tot_liab_and_equity))

    return {
        'currentAssets': cur_assets,
        'totalCurrentAssets': float(tot_cur_assets),
        'fixedAssets': fix_assets,
        'totalFixedAssets': float(tot_fix_assets),
        'totalAssets': float(tot_assets),
        'currentLiabilities': liab_rows,
        'totalLiabilities': float(tot_liab),
        'equityAccounts': eq_rows,
        'totalEquityAccounts': float(tot_eq_accs),
        'periodProfit': float(period_profit),
        'totalEquity': float(tot_equity),
        'totalLiabilitiesAndEquity': float(tot_liab_and_equity),
        'isBalanced': diff == DEC_0,
        'diff': float(diff),
    }


def get_trial_balance_pg(params=None):
    """استخراج ميزان المراجعة بالمجاميع والأرصدة الختامية بدقة Decimal (0.0001) وتوازن صفري صارم"""
    params = params or {}
    start = clean_str(params.get('start_date') or params.get('start') or '') or None
    end = clean_str(params.get('end_date') or params.get('end') or '') or None

    query = """
        SELECT
            a.id, a.account_code as code, a.account_name as name,
            a.account_type as type, a.normal_balance,
            COALESCE(a.opening_balance, 0.0000) as opening,
            COALESCE(SUM(CASE WHEN %s::date IS NOT NULL AND j.entry_date::date < %s::date THEN (l.debit_base - l.credit_base) ELSE 0.0000 END), 0.0000) as prior_net,
            COALESCE(SUM(CASE WHEN (%s::date IS NULL OR j.entry_date::date >= %s::date) AND (%s::date IS NULL OR j.entry_date::date <= %s::date) THEN l.debit_base ELSE 0.0000 END), 0.0000) as total_debit,
            COALESCE(SUM(CASE WHEN (%s::date IS NULL OR j.entry_date::date >= %s::date) AND (%s::date IS NULL OR j.entry_date::date <= %s::date) THEN l.credit_base ELSE 0.0000 END), 0.0000) as total_credit
        FROM chart_of_accounts a
        LEFT JOIN (
            journal_entry_lines l
            JOIN journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no) AND j.status IN ('Posted', 'Reversed')
        ) ON (
            a.id = l.account_id
            OR a.account_code = l.account_id
            OR REPLACE(REPLACE(a.id, 'ACC-', ''), 'ACC_', '') = REPLACE(REPLACE(l.account_id, 'ACC-', ''), 'ACC_', '')
            OR a.account_code = REPLACE(REPLACE(l.account_id, 'ACC-', ''), 'ACC_', '')
        )
        WHERE (a.is_group = FALSE OR a.is_group IS NULL)
        GROUP BY a.id, a.account_code, a.account_name, a.account_type, a.normal_balance, a.opening_balance
        ORDER BY a.account_code ASC;
    """
    rows = execute_query(query, params=(start, start, start, start, end, end, start, start, end, end), fetch_all=True) or []

    tb_rows = []
    g_open = g_deb = g_crd = g_deb_bal = g_crd_bal = DEC_0

    for r in rows:
        code = str(r.get('code') or '')
        raw_norm = str(r.get('normal_balance') or '').strip().lower()
        atype = str(r.get('type') or '').lower()
        is_credit = raw_norm in ('credit', 'دائن') or any(k in atype for k in ('خصوم', 'حقوق', 'إيراد', 'liab', 'equity', 'rev')) or (code and code[0] in ('2', '3', '4'))
        nature = 'credit' if is_credit else 'debit'

        op, p_net = to_dec(r.get('opening')), to_dec(r.get('prior_net'))
        eff_open = to_dec(op - p_net) if is_credit else to_dec(op + p_net)
        t_deb, t_crd = to_dec(r.get('total_debit')), to_dec(r.get('total_credit'))

        tot_deb = to_dec((DEC_0 if is_credit else eff_open) + t_deb)
        tot_crd = to_dec((eff_open if is_credit else DEC_0) + t_crd)
        net_diff = to_dec(tot_deb - tot_crd)

        if net_diff > DEC_0:
            c_deb, c_crd = net_diff, DEC_0
        elif net_diff < DEC_0:
            c_deb, c_crd = DEC_0, to_dec(abs(net_diff))
        else:
            c_deb, c_crd = DEC_0, DEC_0

        if eff_open != DEC_0 or t_deb > DEC_0 or t_crd > DEC_0:
            tb_rows.append({
                'id': r['id'], 'code': code, 'name': r['name'],
                'type': r['type'] or ('أصول' if not is_credit else 'خصوم'),
                'nature': nature,
                'opening_balance_base': float(eff_open),
                'total_debit_base': float(t_deb),
                'total_credit_base': float(t_crd),
                'debit_balance_base': float(c_deb),
                'credit_balance_base': float(c_crd),
            })
            g_open = to_dec(g_open + eff_open)
            g_deb = to_dec(g_deb + t_deb)
            g_crd = to_dec(g_crd + t_crd)
            g_deb_bal = to_dec(g_deb_bal + c_deb)
            g_crd_bal = to_dec(g_crd_bal + c_crd)

    diff_movements = to_dec(abs(g_deb - g_crd))
    diff_balances = to_dec(abs(g_deb_bal - g_crd_bal))
    return {
        'rows': tb_rows,
        'grand_total_opening': float(g_open),
        'grand_total_debit': float(g_deb),
        'grand_total_credit': float(g_crd),
        'grand_total_debit_balance': float(g_deb_bal),
        'grand_total_credit_balance': float(g_crd_bal),
        'is_balanced': diff_movements == DEC_0 and diff_balances == DEC_0,
        'diff': float(max(diff_movements, diff_balances)),
    }
