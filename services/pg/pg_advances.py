# services/pg/pg_advances.py
# Employee cash advances, FIFO payroll recovery, and Decimal/IFRS ledger enforcement

import logging
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_exchange_rate, resolve_account_id, resolve_leaf_account, normalize_currency_code
from .pg_sequences import get_next_sequence_number
from .pg_audit import resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from erp_core.accounting.posting_contract import post_journal_entry
from services.security import assert_period_open, assert_sufficient_cash_balance

logger = logging.getLogger("LittlePrincesses_PG_Advances")
_ADV_COL_READY = False


def _ensure_advance_remaining_column(cur=None):
    """Runtime DDL disabled (No Runtime DDL). Column managed via migrations/003."""
    global _ADV_COL_READY
    _ADV_COL_READY = True
    return None


def settle_employee_advances_fifo(cur, emp_id, emp_name, deduction_amount):
    """خصم السلف القائمة للموظف بأسلوب FIFO داخل نفس معاملة صرف الرواتب ومنع تجاوز الرصيد"""
    ded = to_dec(deduction_amount or 0)
    if ded <= DEC_0:
        return []
    _ensure_advance_remaining_column(cur)
    cur.execute("""
        SELECT id, amount, COALESCE(remaining_amount, amount) AS rem_amt, status
        FROM employee_advances
        WHERE (employee_id = %s OR employee_name = %s)
          AND LOWER(COALESCE(status, 'active')) NOT IN ('settled', 'deducted', 'closed', 'cancelled')
          AND COALESCE(remaining_amount, amount) > 0
        ORDER BY advance_date ASC, created_at ASC
        FOR UPDATE;
    """, (emp_id, emp_name))
    open_rows = cur.fetchall() or []
    total_open = sum((to_dec(r['rem_amt'] or 0) for r in open_rows), DEC_0)
    if ded > total_open:
        raise ValueError(f"مبلغ استقطاع السلفة ({float(ded):,.2f}) يتجاوز رصيد السلف القائمة للموظف ({float(total_open):,.2f})")
    rem_to_apply, settled_ids = ded, []
    for r in open_rows:
        if rem_to_apply <= DEC_0:
            break
        row_rem = to_dec(r['rem_amt'] or 0)
        take = min(rem_to_apply, row_rem)
        new_rem = to_dec(row_rem - take)
        new_status = 'settled' if new_rem <= DEC_0 else 'active'
        cur.execute("UPDATE employee_advances SET remaining_amount = %s, status = %s WHERE id = %s;", (new_rem, new_status, r['id']))
        rem_to_apply = to_dec(rem_to_apply - take)
        settled_ids.append(r['id'])
    return settled_ids


def add_advance(payload):
    data = payload.get('data') or payload
    emp_id = clean_str(data.get('emp_id') or data.get('employee_id'))
    emp_name = clean_str(data.get('emp_name') or data.get('name') or data.get('employee_name'))
    amount_dec = to_dec(data.get('amount') or 0)
    if amount_dec <= DEC_0:
        raise ValueError("مبلغ السلفة يجب أن يكون أكبر من الصفر")

    adv_date = clean_str(data.get('advance_date') or data.get('date')) or today_str()
    notes = clean_str(data.get('notes') or f"سلفة نقدية للموظف {emp_name}")
    month = clean_str(data.get('month')) or adv_date[:7]

    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')
    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, adv_date)
        resolved_user = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)
        curr = normalize_currency_code(clean_str(data.get('currency') or base_curr)) or base_curr
        rate_dec = to_dec(resolve_exchange_rate(cur, curr, 1.0))
        if rate_dec <= DEC_0:
            rate_dec = to_dec(1)
        base_dec = to_dec(amount_dec * rate_dec) if curr != base_curr else amount_dec

        if emp_id:
            cur.execute("SELECT id, name FROM employees WHERE id = %s LIMIT 1;", (emp_id,))
            row = cur.fetchone()
            if row and not emp_name:
                emp_name = row['name']
        elif emp_name:
            cur.execute("SELECT id, name FROM employees WHERE name = %s LIMIT 1;", (emp_name,))
            row = cur.fetchone()
            if row:
                emp_id, emp_name = row['id'], row['name']

        if not emp_id:
            emp_id = get_next_sequence_number(cur, 'EMP', fallback_prefix='EMP-')
            cur.execute("""
                INSERT INTO employees (id, name, role, type, currency, status)
                VALUES (%s, %s, 'خياط', 'راتب شهري', %s, 'نشط')
                ON CONFLICT (id) DO NOTHING;
            """, (emp_id, emp_name or 'موظف', base_curr))

        pay_id = generate_id("PAY")
        pay_no = get_next_sequence_number(cur, 'PV', fallback_prefix='PV-')
        jv_id = generate_id("JV")
        jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')

        raw_credit = resolve_account_id(cur, data.get('account_id') or data.get('box_code') or 'ACC-101', 'ACC-101-1', currency=curr)
        credit_acc = resolve_leaf_account(cur, raw_credit, curr)
        debit_acc = resolve_leaf_account(cur, resolve_account_id(cur, 'ACC-107', 'ACC-107'), curr)
        assert_sufficient_cash_balance(cur, credit_acc, base_dec)

        cur.execute("""
            INSERT INTO payments (
                id, payment_no, payment_type, date, amount, currency,
                exchange_rate, base_amount, party_name, payment_method, account_id, target_account_id, notes, status, created_at
            ) VALUES (%s, %s, 'Payment', %s, %s, %s, %s, %s, %s, 'Cash', %s, %s, %s, 'Confirmed', CURRENT_TIMESTAMP);
        """, (pay_id, pay_no, adv_date, amount_dec, curr, rate_dec, base_dec, emp_name, credit_acc, debit_acc, notes))

        post_journal_entry(
            cur, entry_id=jv_id, entry_no=jv_no, entry_date=adv_date, description=notes,
            lines=[
                (debit_acc, f"سلفة نقدية: {emp_name}", amount_dec, DEC_0, base_dec, DEC_0),
                (credit_acc, f"صرف سلفة نقدية للموظف {emp_name}", DEC_0, amount_dec, DEC_0, base_dec),
            ],
            ref_type='Advance', ref_id=pay_id, currency=curr, exchange_rate=rate_dec, notes=notes, created_by=resolved_user,
            debit_account_id=debit_acc, credit_account_id=credit_acc, amount=amount_dec, base_amount=base_dec,
        )
        refresh_chart_balances_atomic(cur)

        cur.execute("""
            UPDATE payroll SET deductions = deductions + %s
            WHERE (employee_id = %s OR employee_name = %s) AND month = %s
              AND COALESCE(status, '') NOT LIKE '%%تم الصرف%%'
              AND LOWER(COALESCE(status, '')) NOT IN ('paid', 'disbursed', 'posted');
        """, (amount_dec, emp_id, emp_name, month))

        _ensure_advance_remaining_column(cur)
        adv_id = f"ADV-{pay_id}"
        cur.execute("""
            INSERT INTO employee_advances (
                id, employee_id, employee_name, amount, remaining_amount, currency, payment_method,
                cash_account_id, notes, advance_date, month_deduction, status, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, 'cash', %s, %s, %s, %s, 'active', CURRENT_TIMESTAMP)
            ON CONFLICT (id) DO NOTHING;
        """, (adv_id, emp_id, emp_name, amount_dec, amount_dec, curr, credit_acc, notes, adv_date, month))

    logger.info(f" تم صرف وتسجيل سلفة للموظف {emp_name} بمبلغ {float(amount_dec)} سند {pay_no} وقيد {jv_no}")
    return {
        "success": True, "advance_id": adv_id, "payment_no": pay_no, "entry_no": jv_no,
        "amount": float(amount_dec), "employee_id": emp_id,
        "message": f"تم تسجيل السلفة للموظف ({emp_name}) بمبلغ {float(amount_dec):,.0f} {curr} بنجاح ",
        "voucher": {
            "id": pay_id, "voucher_no": pay_no, "entry_no": jv_no, "employee_name": emp_name,
            "employee_id": emp_id, "amount": float(amount_dec), "currency": curr,
            "account_id": credit_acc, "notes": notes, "date": adv_date,
        },
    }


def get_advances(params=None):
    emp_name = clean_str(params.get('employee_name') or params.get('name')) if isinstance(params, dict) else None
    month = clean_str(params.get('month')) if isinstance(params, dict) else None
    _ensure_advance_remaining_column()
    with get_db_cursor() as cur:
        query = """
            SELECT p.*, p.party_name as employee_name, jv.entry_no as jv_no,
                   jv.entry_no as entry_no, coa.account_name as box_name, coa.account_name as account_name,
                   ea.status as adv_status, ea.remaining_amount as adv_remaining
            FROM payments p
            LEFT JOIN employee_advances ea ON ea.id = ('ADV-' || p.id)
            LEFT JOIN journal_entries jv ON jv.ref_id = p.id AND jv.ref_type = 'Advance'
            LEFT JOIN chart_of_accounts coa ON p.account_id = coa.id OR p.account_id = coa.account_code
            WHERE p.payment_type = 'Payment'
              AND (p.payment_no LIKE %s OR p.notes ILIKE %s OR p.notes ILIKE %s)
        """
        args = ['PAY-ADV%', '%سلفة%', '%سلف%']
        if emp_name:
            query += " AND (p.party_name = %s OR p.notes ILIKE %s)"
            args.extend([emp_name, f"%{emp_name}%"])
        if month:
            query += " AND to_char(p.date, 'YYYY-MM') = %s"
            args.append(month)
        cur.execute(query + " ORDER BY p.date DESC, p.created_at DESC;", tuple(args))
        rows = cur.fetchall()
        for r in rows:
            if r.get('created_at'): r['created_at'] = str(r['created_at'])
            if r.get('date'): r['date'] = str(r['date'])
            amt_f = float(r.get('amount') or 0.0)
            r['amount'] = amt_f
            if r.get('base_amount'): r['base_amount'] = float(r['base_amount'])
            adv_st = str(r.get('adv_status') or 'active').lower()
            rem_f = float(r['adv_remaining']) if r.get('adv_remaining') is not None else (0.0 if adv_st in ('settled', 'deducted', 'closed') else amt_f)
            is_settled = (adv_st in ('settled', 'deducted', 'closed')) or (rem_f <= 0)
            r['status'], r['is_settled'], r['remaining_amount'] = ('settled' if is_settled else 'active'), is_settled, (0.0 if is_settled else rem_f)
        return rows
