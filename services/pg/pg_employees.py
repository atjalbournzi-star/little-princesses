import logging
from .db_pool import get_db_cursor, clean_num, clean_str, today_str
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, get_active_user_context
from services.security.input_validator import validate_phone

logger = logging.getLogger("LittlePrincesses_PG_Employees")


def get_employees(params=None):
    with get_db_cursor() as cur:
        cur.execute("""
            WITH active_po AS (
                SELECT po.id, po.cutter_id, po.cutter_name, po.tailor_id, po.assigned_tailor_id, po.tailor_name,
                       po.embroiderer_id, po.embroiderer_name, po.finisher_id, po.finisher_name,
                       po.packager_id, po.packager_name
                FROM production_orders po
                WHERE po.status NOT IN ('Completed', 'Delivered', 'Cancelled', 'مكتمل', 'تم التسليم', 'ملغي', 'Ready', 'جاهز')
                  AND po.stage NOT ILIKE '%تسليم%' AND po.stage NOT ILIKE '%جاهز%'
                  AND COALESCE(po.progress, 0) < 100
                  AND (
                      po.order_id IS NULL OR EXISTS (
                          SELECT 1 FROM orders o WHERE (o.id = po.order_id OR o.order_no = po.order_id)
                            AND o.status NOT IN ('Delivered', 'Cancelled', 'تم التسليم', 'ملغي', 'مكتمل', 'Completed')
                      )
                  )
            ),
            task_counts AS (
                SELECT e.id AS emp_id, COUNT(DISTINCT po.id) AS cnt
                FROM employees e
                JOIN active_po po ON (
                    po.cutter_id = e.id OR po.cutter_name = e.name OR po.cutter_name = e.full_name OR
                    po.tailor_id = e.id OR po.assigned_tailor_id = e.id OR po.tailor_name = e.name OR po.tailor_name = e.full_name OR
                    po.embroiderer_id = e.id OR po.embroiderer_name = e.name OR po.embroiderer_name = e.full_name OR
                    po.finisher_id = e.id OR po.finisher_name = e.name OR po.finisher_name = e.full_name OR
                    po.packager_id = e.id OR po.packager_name = e.name OR po.packager_name = e.full_name
                )
                GROUP BY e.id
            )
            SELECT e.*, COALESCE(tc.cnt, 0) AS active_tasks_count
            FROM employees e
            LEFT JOIN task_counts tc ON tc.emp_id = e.id
            ORDER BY e.created_at DESC;
        """)
        rows = cur.fetchall()
        for r in rows:
            if r.get('created_at'):
                r['created_at'] = str(r['created_at'])
            if r.get('updated_at'):
                r['updated_at'] = str(r['updated_at'])
            sal = float(r.get('salary') or 0.0)
            r['salary'] = r['baseSalary'] = r['base_salary'] = sal
            pw = float(r.get('piece_rate') or r.get('piece_wage') or r.get('pieceRate') or r.get('pieceWage') or sal)
            r['piece_rate'] = r['piece_wage'] = pw
            r['hire_date'] = str(r['hire_date']) if r.get('hire_date') else today_str()
            r['hireDate'] = r['hire_date']
            r['type'] = r['employment_type'] = r.get('type') or r.get('employment_type') or 'راتب شهري'
            r['full_name'] = r.get('full_name') or r.get('name')
            raw_st = str(r.get('status') or 'نشط')
            r['status'] = 'نشط' if raw_st in ('Active', 'active', 'نشط') else 'موقوف'
            r['active_tasks_count'] = int(r.get('active_tasks_count') or 0)
            r['annual_leave_days'] = float(r.get('annual_leave_days') if r.get('annual_leave_days') is not None else 30.0)
            r['eosb_accrued_balance'] = float(r.get('eosb_accrued_balance') or 0.0)
            r['leave_accrued_days'] = float(r.get('leave_accrued_days') or 0.0)
            r['leave_accrued_balance'] = float(r.get('leave_accrued_balance') or 0.0)
        return rows


def _format_emp_dict(res, default_type, default_hire_date, default_status):
    if res.get('created_at'):
        res['created_at'] = str(res['created_at'])
    if res.get('updated_at'):
        res['updated_at'] = str(res['updated_at'])
    sal = float(res.get('salary') or 0.0)
    res['salary'] = res['baseSalary'] = res['base_salary'] = sal
    pw = float(res.get('piece_rate') or res.get('piece_wage') or sal)
    res['piece_rate'] = res['piece_wage'] = pw
    res['hire_date'] = str(res['hire_date']) if res.get('hire_date') else default_hire_date
    res['hireDate'] = res['hire_date']
    res['type'] = res['employment_type'] = res.get('type') or res.get('employment_type') or default_type
    res['full_name'] = res.get('full_name') or res.get('name')
    res['status'] = res.get('status') or default_status
    return res


def add_employee(payload):
    data = payload.get('data') or payload
    emp_id = clean_str(data.get('id'))
    name = clean_str(data.get('name') or data.get('full_name') or data.get('employee_name'))
    full_name = clean_str(data.get('full_name') or name)
    role = clean_str(data.get('role') or data.get('position') or 'خياط')
    emp_type = clean_str(data.get('type') or data.get('employment_type') or 'راتب شهري')
    employment_type = clean_str(data.get('employment_type') or emp_type)
    phone = validate_phone(clean_str(data.get('phone') or ''), required=False)
    salary = clean_num(data.get('salary') or data.get('baseSalary') or data.get('base_salary'))
    currency = clean_str(data.get('currency') or 'YER')
    hire_date = clean_str(data.get('hire_date') or data.get('hireDate')) or today_str()
    annual_leave_days = clean_num(data.get('annual_leave_days')) if data.get('annual_leave_days') is not None else 30.0
    status = clean_str(data.get('status') or 'نشط')
    notes = clean_str(data.get('notes') or '')

    with get_db_cursor(commit=True) as cur:
        existing = None
        if emp_id:
            cur.execute("SELECT id, name, role, type, salary, phone FROM employees WHERE id = %s;", (emp_id,))
            existing = cur.fetchone()

        if not existing and name:
            cur.execute("""
                SELECT id, name, role, type, salary, phone FROM employees
                WHERE TRIM(LOWER(name)) = TRIM(LOWER(%s))
                  AND TRIM(LOWER(role)) = TRIM(LOWER(%s))
                  AND (
                      (phone IS NOT NULL AND TRIM(phone) != '' AND TRIM(phone) = TRIM(%s))
                      OR ((phone IS NULL OR TRIM(phone) = '') AND (%s = ''))
                  )
                ORDER BY created_at ASC LIMIT 1;
            """, (name, role, phone, phone))
            existing = cur.fetchone()
            if existing:
                logger.warning("Duplicate employee detected: %s (Reusing existing ID: %s)", name, existing['id'])
                emp_id = existing['id']

        is_update = bool(existing)
        if is_update:
            emp_id = existing['id']
        else:
            emp_id = get_next_sequence_number(cur, 'EMP', fallback_prefix='EMP-')

        cur.execute("""
            INSERT INTO employees (id, name, full_name, role, type, employment_type, phone, salary, currency, hire_date, annual_leave_days, status, notes, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name, full_name = EXCLUDED.full_name, role = EXCLUDED.role,
                type = EXCLUDED.type, employment_type = EXCLUDED.employment_type, phone = EXCLUDED.phone,
                salary = EXCLUDED.salary, currency = EXCLUDED.currency, hire_date = EXCLUDED.hire_date,
                annual_leave_days = EXCLUDED.annual_leave_days, status = EXCLUDED.status, notes = EXCLUDED.notes, updated_at = CURRENT_TIMESTAMP
            RETURNING *;
        """, (emp_id, name, full_name, role, emp_type, employment_type, phone, salary, currency, hire_date, annual_leave_days, status, notes))
        res = dict(cur.fetchone())

        user_ctx = get_active_user_context('admin')
        new_val = {'id': emp_id, 'name': name, 'role': role, 'salary': salary, 'status': status}
        log_audit_event(
            entity_type='employees', entity_id=emp_id,
            action='UPDATE' if is_update else 'INSERT',
            old_values=dict(existing) if existing else None, new_values=new_val,
            user_id=user_ctx, document_no=emp_id,
            details=f"{'تحديث' if is_update else 'إضافة'} بيانات الموظف {name} ({emp_id})", cur=cur
        )
        return _format_emp_dict(res, emp_type, hire_date, status)


def delete_employee(payload):
    data = payload.get('data') or payload
    emp_id = clean_str(data.get('id'))
    user_ctx = get_active_user_context('admin')
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, name, role FROM employees WHERE id = %s;", (emp_id,))
        emp_row = cur.fetchone()
        emp_name = emp_row['name'] if emp_row else emp_id
        from .pg_ifrs_reversal import assert_employee_deletable
        assert_employee_deletable(cur, emp_id)
        cur.execute("DELETE FROM payroll WHERE employee_id = %s;", (emp_id,))
        cur.execute("DELETE FROM employees WHERE id = %s;", (emp_id,))
        log_audit_event(
            entity_type='employees', entity_id=emp_id, action='DELETE',
            old_values=dict(emp_row) if emp_row else {'id': emp_id}, user_id=user_ctx,
            document_no=emp_id, details=f"حذف الموظف {emp_name} ({emp_id})", cur=cur
        )
    return {"success": True, "deleted": True, "id": emp_id}
