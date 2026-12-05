# services/pg/pg_payroll_post.py
# Compound payroll disbursement (ACC-203 + ACC-501 / ACC-107 + Treasury) with Double-Pay & IFRS Guards

import datetime
import logging
import time
import uuid
from .db_pool import get_db_cursor, clean_num, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import (
    resolve_exchange_rate, resolve_account_id, resolve_leaf_account,
    resolve_labor_liability_account, resolve_labor_expense_account,
)
from .pg_sequences import get_next_sequence_number
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_advances import settle_employee_advances_fifo
from .journal_lines_helper import post_journal_entry_atomic
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_PayrollPost")


def _is_paid_status(status_val, pay_date=None):
    st = str(status_val or '')
    return ('تم الصرف' in st) or (st.lower() in ('paid', 'disbursed', 'posted')) or (pay_date is not None and 'معلق' not in st)


def add_payroll_batch(payload):
    data = payload.get('data') or payload
    records = data.get('records', [])
    if not records and isinstance(data, list):
        records = data
    elif not records and isinstance(data, dict) and (data.get('empName') or data.get('name') or data.get('employee_name')):
        records = [data]

    created = []
    with get_db_cursor(commit=True) as cur:
        base_curr = resolve_base_currency(cur)
        for r in records:
            p_id, p_no = clean_str(r.get('id')), clean_str(r.get('payroll_no'))
            emp_name = clean_str(r.get('empName') or r.get('employee_name') or r.get('name') or 'موظف')
            emp_id = clean_str(r.get('empId') or r.get('employee_id'))
            emp_row = None
            if emp_id:
                cur.execute("SELECT id, name FROM employees WHERE id = %s LIMIT 1;", (emp_id,))
                emp_row = cur.fetchone()
            if not emp_row:
                cur.execute("SELECT id, name FROM employees WHERE name = %s LIMIT 1;", (emp_name,))
                emp_row = cur.fetchone()
            if emp_row:
                emp_id, emp_name = emp_row['id'], emp_row['name']
            if not emp_id:
                emp_id = get_next_sequence_number(cur, 'EMP', fallback_prefix='EMP-')
                cur.execute("INSERT INTO employees (id, name, role, type, currency, status) VALUES (%s, %s, 'خياط', %s, %s, 'نشط') ON CONFLICT (id) DO NOTHING;", (emp_id, emp_name, clean_str(r.get('type') or 'راتب شهري'), base_curr))

            month = clean_str(r.get('month')) or datetime.date.today().strftime("%Y-%m")
            basic = to_dec(r.get('baseValue') if r.get('baseValue') is not None else (r.get('basic_salary') or r.get('totalDue') or r.get('salary') or 0))
            allowances = to_dec(r.get('allowances') if r.get('allowances') is not None else (r.get('bonus') or 0))
            deductions = to_dec(r.get('deductions') or r.get('deduction') or 0)
            curr = clean_str(r.get('currency') or base_curr)
            status, emp_type = clean_str(r.get('status') or 'معلق'), clean_str(r.get('type') or 'راتب شهري')
            pieces_count, notes = int(clean_num(r.get('piecesCount') or 0)), clean_str(r.get('piecesStatement') or r.get('notes') or '')

            cur.execute("SELECT id, payroll_no, status, payment_date FROM payroll WHERE (employee_id = %s OR employee_name = %s) AND month = %s LIMIT 1 FOR UPDATE;", (emp_id, emp_name, month))
            exist_row = cur.fetchone()
            if exist_row:
                if _is_paid_status(exist_row.get('status'), exist_row.get('payment_date')):
                    created.append(exist_row['id'])
                    continue
                p_id, p_no = exist_row['id'], exist_row.get('payroll_no') or p_no
            else:
                p_id = p_id or generate_id("PAY")
                p_no = p_no or f"PR-{month.replace('-', '')}-{uuid.uuid4().hex[:4].upper()}"

            cur.execute("""
                INSERT INTO payroll (id, payroll_no, employee_id, employee_name, month, type, pieces_count, basic_salary, allowances, deductions, currency, payment_date, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    basic_salary = EXCLUDED.basic_salary, allowances = EXCLUDED.allowances, deductions = EXCLUDED.deductions,
                    type = EXCLUDED.type, pieces_count = EXCLUDED.pieces_count, status = EXCLUDED.status, notes = EXCLUDED.notes;
            """, (p_id, p_no, emp_id, emp_name, month, emp_type, pieces_count, basic, allowances, deductions, curr, status, notes))
            created.append(p_id)
    return {"created_count": len(created), "ids": created, "success": True}


def disburse_employee_payroll_entry(cur, r, month, credit_acc, is_bulk=False):
    """تفكيك وصرف راتب موظف بقيد محاسبي مركب (203 للقطع، 501 للراتب، 107 للسلف، 101 للصافي) مع منع الصرف المزدوج"""
    p_id = clean_str(r.get('id') or r.get('payroll_id'))
    emp_id = clean_str(r.get('empId') or r.get('employee_id'))
    emp_name = clean_str(r.get('name') or r.get('empName') or r.get('employee_name') or 'موظف')
    deductions = to_dec(r.get('deduction') or r.get('deductions') or 0)

    cur.execute("SELECT id, name, type, salary FROM employees WHERE id = %s OR name = %s LIMIT 1;", (emp_id, emp_name))
    emp_db = cur.fetchone()
    if emp_db:
        emp_id, emp_name = emp_db['id'], emp_db['name']
    emp_type = emp_db.get('type') if emp_db else clean_str(r.get('type') or 'راتب شهري')
    base_fixed = to_dec(emp_db.get('salary') or 0) if emp_db else to_dec(r.get('baseSalary') or 0)

    cur.execute("""
        SELECT id, payroll_no, status, payment_date FROM payroll
        WHERE (id = %s AND %s != '') OR (employee_id = %s AND month = %s)
        LIMIT 1 FOR UPDATE;
    """, (p_id, p_id, emp_id, month))
    pr_row = cur.fetchone()
    if pr_row and _is_paid_status(pr_row.get('status'), pr_row.get('payment_date')):
        raise ValueError(f"مخالفة حوكمة (IFRS): راتب الموظف [{emp_name}] لشهر [{month}] تم صرفه مسبقاً ولا يمكن تكرار الصرف.")

    cur.execute("""
        SELECT id, production_order_id, COALESCE(piece_rate_amount, 0.0) as amount, COALESCE(pieces_count, 1) as count
        FROM piece_rate_logs
        WHERE (worker_id = %s OR worker_name = %s) AND paid_at IS NULL
          AND (payment_status IN ('Accrued', 'pending', 'معلق', 'Pending') OR payment_status IS NULL)
          AND (qa_status ILIKE '%%pass%%' OR qa_status ILIKE '%%approv%%')
        FOR UPDATE;
    """, (emp_id, emp_name))
    locked_prl = cur.fetchall()
    locked_ids = [row['id'] for row in locked_prl]
    real_piece_wages = sum((to_dec(row['amount']) * int(row['count']) for row in locked_prl), DEC_0)
    real_piece_cnt = sum(int(row['count']) for row in locked_prl)

    extra_bonus = to_dec(next((r[k] for k in ('extra_bonus', 'extraBonus', 'bonus', 'allowances') if r.get(k) is not None), 0))
    if emp_type == 'بالقطعة':
        base_val = real_piece_wages if real_piece_wages > DEC_0 else to_dec(r.get('baseSalary') or 0)
        piece_part = real_piece_wages
        salary_part = to_dec((base_val - real_piece_wages) + extra_bonus) if real_piece_wages == DEC_0 else extra_bonus
        bonus_col = extra_bonus
    else:
        base_val, piece_part = base_fixed, real_piece_wages
        salary_part, bonus_col = to_dec(base_fixed + extra_bonus), to_dec(real_piece_wages + extra_bonus)

    gross = to_dec(piece_part + salary_part)
    if gross <= DEC_0:
        return None
    if deductions > gross:
        raise ValueError(f"مبلغ الاستقطاعات ({float(deductions):,.2f}) يتجاوز إجمالي مستحقات الموظف ({float(gross):,.2f})")
    eff_ded, net = deductions, to_dec(gross - deductions)
    if net <= DEC_0:
        return None

    base_curr = resolve_base_currency(cur)
    curr = clean_str(r.get('currency') or base_curr)
    rate = to_dec(resolve_exchange_rate(cur, curr, 1.0))
    rate = rate if rate > DEC_0 else to_dec(1)
    base_piece, base_salary = to_dec(piece_part * rate), to_dec(salary_part * rate)
    base_gross, base_ded = to_dec(base_piece + base_salary), to_dec(eff_ded * rate)
    base_net = to_dec(base_gross - base_ded)

    credit_acc = resolve_leaf_account(cur, credit_acc, curr)
    payable_acc = resolve_leaf_account(cur, resolve_labor_liability_account(cur, 'ACC-203'), curr)
    expense_acc = resolve_leaf_account(cur, resolve_labor_expense_account(cur, 'ACC-501'), curr)
    advance_acc = resolve_leaf_account(cur, resolve_account_id(cur, 'ACC-107', 'ACC-107'), curr)
    target_acc = payable_acc if (piece_part > DEC_0 and (emp_type == 'بالقطعة' or piece_part >= salary_part)) else expense_acc

    tag = ' [صرف مجمع]' if is_bulk else ' [تم الصرف]'
    if pr_row:
        p_id = pr_row['id']
        cur.execute("UPDATE payroll SET status = 'تم الصرف', basic_salary = %s, allowances = %s, deductions = %s, pieces_count = %s, payment_date = CURRENT_DATE, notes = COALESCE(notes, '') || %s WHERE id = %s;", (base_val, bonus_col, eff_ded, real_piece_cnt, tag, p_id))
    else:
        p_id = p_id or generate_id("PAY")
        p_no = f"PR-{month.replace('-', '')}-{uuid.uuid4().hex[:4].upper()}"
        cur.execute("INSERT INTO payroll (id, payroll_no, employee_id, employee_name, month, type, pieces_count, basic_salary, allowances, deductions, currency, payment_date, status, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, 'تم الصرف', %s);", (p_id, p_no, emp_id, emp_name, month, emp_type, real_piece_cnt, base_val, bonus_col, eff_ded, curr, tag.strip()))

    pay_id, pay_no = generate_id("PAY"), f"PAY-SAL-{int(time.time())}-{uuid.uuid4().hex[:4].upper()}"
    pay_desc = f"صرف {'مسير مجمع' if is_bulk else 'راتب'} شهر {month} للموظف: {emp_name}"
    cur.execute("INSERT INTO payments (id, payment_no, payment_type, date, amount, currency, exchange_rate, base_amount, party_name, payment_method, account_id, target_account_id, notes, status, created_at) VALUES (%s, %s, 'Payment', CURRENT_DATE, %s, %s, %s, %s, %s, 'Cash', %s, %s, %s, 'Confirmed', CURRENT_TIMESTAMP);", (pay_id, pay_no, net, curr, rate, base_net, emp_name, credit_acc, target_acc, pay_desc))

    jv_id, jv_no = generate_id("JV"), f"JV-SAL-{int(time.time())}-{uuid.uuid4().hex[:4].upper()}"
    pay_lines = []
    if piece_part > DEC_0:
        pay_lines.append((payable_acc, f"إقفال مستحقات أجور قطع شهر {month}: {emp_name}", piece_part, DEC_0, base_piece, DEC_0))
    if salary_part > DEC_0:
        pay_lines.append((expense_acc, f"استحقاق راتب ومكافآت شهر {month}: {emp_name}", salary_part, DEC_0, base_salary, DEC_0))
    if eff_ded > DEC_0:
        pay_lines.append((advance_acc, f"استرداد وتسوية سلف موظف: {emp_name}", DEC_0, eff_ded, DEC_0, base_ded))
        settle_employee_advances_fifo(cur, emp_id, emp_name, eff_ded)
    pay_lines.append((credit_acc, f"صرف صافي راتب شهر {month}: {emp_name}", DEC_0, net, DEC_0, base_net))
    post_journal_entry_atomic(cur, entry_id=jv_id, entry_no=jv_no, description=f"قيد صرف مسير رواتب شهر {month} للموظف {emp_name}", debit_account_id=target_acc, credit_account_id=credit_acc,
        amount=gross, base_amount=base_gross, ref_type='Payroll', ref_id=pay_id, currency=curr, exchange_rate=rate, notes=f"مسير رواتب {month}", lines=pay_lines)

    if locked_ids:
        cur.execute("UPDATE piece_rate_logs SET payment_status = 'paid', paid_at = CURRENT_TIMESTAMP, voucher_no = %s WHERE id = ANY(%s) AND paid_at IS NULL;", (pay_no, locked_ids))
        locked_pos = [row['production_order_id'] for row in locked_prl if row.get('production_order_id')]
        if locked_pos: cur.execute("UPDATE tailor_commissions SET status = 'Paid', paid_at = CURRENT_TIMESTAMP, payout_voucher_no = %s WHERE (employee_id = %s OR employee_name = %s) AND production_order_id = ANY(%s) AND status = 'Approved' AND paid_at IS NULL;", (pay_no, emp_id, emp_name, locked_pos))

    return {
        "id": p_id, "emp_name": emp_name, "emp_id": emp_id, "net": float(net), "gross": float(gross),
        "deductions": float(eff_ded), "raw_deductions": float(deductions), "base_salary": float(base_val),
        "allowances": float(bonus_col), "piece_rate_part": float(piece_part), "extra_bonus": float(extra_bonus),
        "pieces_count": real_piece_cnt or int(clean_num(r.get('piecesCount') or 0)),
        "payment_id": pay_id, "payment_no": pay_no, "entry_no": jv_no,
        "target_account_id": target_acc, "currency": curr, "date": today_str(), "month": month,
    }


def post_payroll(payload):
    data = payload.get('data') or payload
    records = data.get('records', [])
    month = clean_str(data.get('month')) or datetime.date.today().strftime("%Y-%m")
    if not records:
        return {"success": False, "message": "لا توجد سجلات رواتب للصرف"}

    processed = []
    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, month)
        base_curr = resolve_base_currency(cur)
        for r in records:
            curr = clean_str(r.get('currency') or base_curr)
            credit_acc = resolve_account_id(cur, data.get('account_id') or data.get('box_code') or 'ACC-101', 'ACC-101-1', currency=curr)
            res = disburse_employee_payroll_entry(cur, r, month, credit_acc, is_bulk=False)
            if res:
                processed.append(res)
        if processed:
            refresh_chart_balances_atomic(cur)

    if not processed:
        return {"success": False, "message": "لا يوجد موظفون بصافي مستحق موجب للصرف (الصافي صفر أو أقل)"}
    logger.info(f" تم صرف رواتب {len(processed)} موظف لشهر {month} بنجاح.")
    return {"success": True, "message": "تم تسليم الراتب وإنشاء القيد المحاسبي المركب ", "processed_records": processed, "count": len(processed), "month": month}
