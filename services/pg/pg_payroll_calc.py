import datetime
import logging
from .db_pool import get_db_cursor, clean_num, clean_str

logger = logging.getLogger("LittlePrincesses_PG_PayrollCalc")

_SQL_UNPAID_PRL = (
    "SELECT prl.id, prl.worker_id, prl.worker_name, prl.stage_id, prl.piece_rate_amount, prl.pieces_count, prl.completed_at, "
    "COALESCE(po.production_order_no, prl.production_order_id, '-') AS order_no, "
    "COALESCE(po.product_name, 'فستان ملكي') AS product_name "
    "FROM piece_rate_logs prl "
    "LEFT JOIN production_orders po ON (po.id = prl.production_order_id OR po.production_order_no = prl.production_order_id) "
    "WHERE prl.paid_at IS NULL "
    "AND (prl.payment_status IN ('Accrued', 'pending', 'Pending', 'معلق') OR prl.payment_status IS NULL) "
    "AND (prl.qa_status ILIKE '%pass%' OR prl.qa_status ILIKE '%approv%');"
)

_SQL_OPEN_ADVANCES = (
    "SELECT employee_id, employee_name, COALESCE(SUM(COALESCE(remaining_amount, amount)), 0.0) AS total_advances "
    "FROM employee_advances "
    "WHERE LOWER(COALESCE(status, 'active')) NOT IN ('settled', 'deducted', 'closed', 'cancelled') "
    "AND COALESCE(remaining_amount, amount) > 0 "
    "GROUP BY employee_id, employee_name;"
)


def _collect_unpaid_pieces(cur):
    cur.execute(_SQL_UNPAID_PRL)
    by_key = {}
    for row in (cur.fetchall() or []):
        for k in (row.get('worker_id'), row.get('worker_name')):
            if k:
                by_key.setdefault(k, []).append(row)
    return by_key


def _dedup_worker_logs(by_key, emp_id, emp_name):
    seen, out = set(), []
    for row in (by_key.get(emp_id) or []) + (by_key.get(emp_name) or []):
        rid = row.get('id')
        if rid not in seen:
            seen.add(rid)
            out.append(row)
    return out


def get_payroll(params=None):
    month = (params.get('month') if isinstance(params, dict) else params) or datetime.date.today().strftime('%Y-%m')

    with get_db_cursor() as cur:
        cur.execute('SELECT * FROM payroll WHERE month = %s ORDER BY created_at DESC;', (month,))
        rows = cur.fetchall() or []
        prl_map = _collect_unpaid_pieces(cur)

    if not rows:
        try:
            from .pg_payroll_post import add_payroll_batch
            calc_recs = calculate_payroll(month)
            if calc_recs:
                add_payroll_batch({'records': calc_recs, 'month': month})
            with get_db_cursor() as cur:
                cur.execute('SELECT * FROM payroll WHERE month = %s ORDER BY created_at DESC;', (month,))
                rows = cur.fetchall() or []
                prl_map = _collect_unpaid_pieces(cur)
        except Exception as e:
            logger.warning(f'Auto-sync payroll warning: {e}')

    for r in rows:
        if r.get('created_at'): r['created_at'] = str(r['created_at'])
        if r.get('payment_date'): r['payment_date'] = str(r['payment_date'])
        e_name, e_id = (r.get('employee_name') or ''), (r.get('employee_id') or '')
        r['empName'], r['employee_name'], r['name'] = e_name, e_name, e_name
        r['empId'], r['employee_id'] = e_id, e_id
        emp_type = r.get('type') or 'راتب شهري'
        r['type'] = emp_type
        st = r.get('status') or 'معلق'
        is_paid = ('تم الصرف' in str(st)) or (str(st).lower() in ('paid', 'disbursed', 'posted')) or bool(r.get('payment_date'))
        base_val = float(r.get('basic_salary') or 0.0)
        allow_val = float(r.get('allowances') or 0.0)
        ded = float(r.get('deductions') or 0.0)
        uniq_logs = [] if is_paid else _dedup_worker_logs(prl_map, e_id, e_name)
        live_pieces_amt = sum(float(c.get('piece_rate_amount') or 0.0) * int(c.get('pieces_count') or 1) for c in uniq_logs)
        live_pieces_cnt = sum(int(c.get('pieces_count') or 1) for c in uniq_logs)
        if emp_type == 'بالقطعة':
            piece_wages = base_val if is_paid else (live_pieces_amt if uniq_logs else base_val)
            extra_bonus = allow_val
            total_due = piece_wages
        else:
            piece_wages = 0.0 if is_paid else live_pieces_amt
            extra_bonus = allow_val if is_paid else max(0.0, allow_val - piece_wages)
            total_due = base_val + piece_wages
        net = float(r.get('net_salary')) if is_paid and r.get('net_salary') is not None else max(0.0, (total_due + extra_bonus) - ded)
        r['baseValue'], r['baseSalary'], r['basic_salary'] = base_val, base_val, base_val
        r['piecesCount'] = int(r.get('pieces_count') or 0) if is_paid else (live_pieces_cnt or int(r.get('pieces_count') or 0))
        r['pieceWages'], r['totalDue'] = piece_wages, total_due
        r['extraBonus'], r['extra_bonus'], r['bonus'] = extra_bonus, extra_bonus, extra_bonus
        r['allowances'], r['deductions'], r['deduction'] = allow_val, ded, ded
        r['netSalary'], r['net_salary'], r['status'] = net, net, st
    return rows


def update_payroll_record(payload):
    data = payload.get('data') or payload
    p_id = clean_str(data.get('id'))
    status = data.get('status')
    bonus = clean_num(data.get('bonus') or data.get('allowances'))
    deductions = clean_num(data.get('deductions') or data.get('deduction'))
    notes = clean_str(data.get('notes') or '')
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE payroll SET status = COALESCE(%s, status), "
            "allowances = CASE WHEN %s > 0 THEN %s ELSE allowances END, "
            "deductions = CASE WHEN %s > 0 THEN %s ELSE deductions END, "
            "notes = CASE WHEN %s != '' THEN %s ELSE notes END WHERE id = %s;",
            (status, bonus, bonus, deductions, deductions, notes, notes, p_id),
        )
    return {'updated': True, 'id': p_id, 'success': True}


def calculate_payroll(payload=None):
    month = (payload.get('month') if isinstance(payload, dict) else payload) or datetime.date.today().strftime('%Y-%m')
    with get_db_cursor() as cur:
        cur.execute("SELECT * FROM employees WHERE status IN ('Active', 'active', 'نشط') ORDER BY name;")
        employees = cur.fetchall() or []
        logs_by_emp = _collect_unpaid_pieces(cur)
        cur.execute(_SQL_OPEN_ADVANCES)
        adv_by_id, adv_by_name = {}, {}
        for row in (cur.fetchall() or []):
            amt = float(row.get('total_advances') or 0.0)
            if row.get('employee_id'):
                adv_by_id[row['employee_id']] = adv_by_id.get(row['employee_id'], 0.0) + amt
            elif row.get('employee_name'):
                adv_by_name[row['employee_name']] = adv_by_name.get(row['employee_name'], 0.0) + amt

        records = []
        for emp in employees:
            e_name, e_id = emp['name'], emp['id']
            e_type = emp.get('type') or 'راتب شهري'
            base_sal = float(emp.get('salary') or 0.0)
            uniq_comm = _dedup_worker_logs(logs_by_emp, e_id, e_name)
            comm_pieces = sum(int(c.get('pieces_count') or 1) for c in uniq_comm)
            comm_total = sum(float(c.get('piece_rate_amount') or 0.0) * int(c.get('pieces_count') or 1) for c in uniq_comm)
            pieces_stmt = '\n'.join([f"- أمر {c['order_no']} ({c['product_name']}): {c['stage_id']} [{float(c['piece_rate_amount']):,.0f}]" for c in uniq_comm])
            if e_type == 'بالقطعة':
                basic_col, allow_col, total_due = comm_total, 0.0, comm_total
            else:
                basic_col, allow_col, total_due = base_sal, comm_total, (base_sal + comm_total)
            deductions = adv_by_id.get(e_id, 0.0) + adv_by_name.get(e_name, 0.0)
            net_sal = max(0.0, total_due - deductions)
            records.append({
                'empId': e_id, 'empName': e_name, 'name': e_name, 'role': emp.get('role') or 'خياط',
                'type': e_type, 'baseValue': basic_col, 'baseSalary': basic_col, 'piecesCount': comm_pieces,
                'totalDue': total_due, 'pieceWages': comm_total, 'extraBonus': 0.0, 'extra_bonus': 0.0,
                'bonus': 0.0, 'allowances': allow_col, 'deductions': deductions, 'deduction': deductions,
                'netSalary': net_sal, 'net_salary': net_sal, 'month': month, 'status': 'معلق', 'piecesStatement': pieces_stmt,
            })
        return records
