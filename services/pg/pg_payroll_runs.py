# services/pg/pg_payroll_runs.py
# Atomic monthly payroll run disbursement with Decimal precision & Migration 011 compliance

import datetime
import json
import logging
import uuid
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_account_id
from .pg_payroll_post import disburse_employee_payroll_entry
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_hr_payslip_queries import build_payslip_snapshot_and_hash
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_PayrollRuns")


def get_or_create_payroll_run(cur, month, base_curr=None):
    cur.execute("SELECT * FROM payroll_runs WHERE month = %s LIMIT 1 FOR UPDATE;", (month,))
    run = cur.fetchone()
    if run:
        return dict(run)
    curr = base_curr or resolve_base_currency(cur)
    run_id = generate_id("PRUN")
    run_no = f"RUN-{month}-{uuid.uuid4().hex[:4].upper()}"
    cur.execute("""
        INSERT INTO payroll_runs (id, run_no, month, run_date, status, total_gross, total_deductions, total_net, currency)
        VALUES (%s, %s, %s, CURRENT_DATE, 'معلق', 0.0, 0.0, 0.0, %s)
        RETURNING *;
    """, (run_id, run_no, month, curr))
    return dict(cur.fetchone())


def disburse_payroll_run_atomic(payload):
    data = payload.get('data') or payload
    records = data.get('records', [])
    month = clean_str(data.get('month')) or datetime.date.today().strftime("%Y-%m")
    account_id = clean_str(data.get('account_id') or 'ACC-101')
    if not records:
        return {"success": False, "message": "لا توجد سجلات رواتب معلقة للصرف المجمع"}

    processed = []
    total_batch_gross, total_batch_deductions, total_batch_net = DEC_0, DEC_0, DEC_0

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, month)
        base_curr = resolve_base_currency(cur)
        run = get_or_create_payroll_run(cur, month, base_curr=base_curr)
        run_id = run['id']

        for r in records:
            curr = clean_str(r.get('currency') or base_curr)
            credit_acc = resolve_account_id(cur, account_id, 'ACC-101-1', currency=curr)
            res = disburse_employee_payroll_entry(cur, r, month, credit_acc, is_bulk=True)
            if not res:
                continue

            item_id = generate_id("PITEM")
            snap, p_hash = build_payslip_snapshot_and_hash(
                item_id=item_id, payroll_run_id=run_id, month=month, employee_id=res['emp_id'], employee_name=res['emp_name'],
                base_amount=res['base_salary'], piece_rate_total=res['piece_rate_part'], incentives=res['extra_bonus'],
                deductions=res['raw_deductions'], advances_recovered=res['deductions'], net_payable=res['net'],
                currency=res['currency'], voucher_no=res['payment_no'], entry_no=res['entry_no'], pieces_count=res['pieces_count'],
            )
            cur.execute("""
                INSERT INTO payroll_items (
                    id, payroll_run_id, employee_id, base_amount, piece_rate_total,
                    incentives, deductions, advances_recovered, net_payable,
                    payment_status, payment_id, voucher_no, entry_no, pieces_count, payslip_hash, payslip_snapshot
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'تم الصرف ', %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (id) DO NOTHING;
            """, (item_id, run_id, res['emp_id'], to_dec(res['base_salary']), to_dec(res['piece_rate_part']),
                  to_dec(res['extra_bonus']), to_dec(res['raw_deductions']), to_dec(res['deductions']), to_dec(res['net']),
                  res['payment_id'], res['payment_no'], res['entry_no'], res['pieces_count'], p_hash, json.dumps(snap, ensure_ascii=False)))

            total_batch_gross = to_dec(total_batch_gross + to_dec(res['gross']))
            total_batch_deductions = to_dec(total_batch_deductions + to_dec(res['deductions']))
            total_batch_net = to_dec(total_batch_net + to_dec(res['net']))
            processed.append({
                "id": res['id'], "emp_id": res['emp_id'], "emp_name": res['emp_name'],
                "net": res['net'], "gross": res['gross'], "deductions": res['deductions'],
                "payment_no": res['payment_no'], "entry_no": res['entry_no'], "target_account_id": res['target_account_id'],
            })

        if not processed:
            return {"success": False, "message": "لا توجد سجلات برصيد صافي موجب للصرف"}

        cur.execute("SET LOCAL app.allow_payroll_run_append = 'on';")
        cur.execute("""
            UPDATE payroll_runs
            SET total_gross = total_gross + %s, total_deductions = total_deductions + %s,
                total_net = total_net + %s, status = 'تم الصرف ', disbursed_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        """, (total_batch_gross, total_batch_deductions, total_batch_net, run_id))
        refresh_chart_balances_atomic(cur)

    logger.info(f" تم صرف المسير المجمع لعدد {len(processed)} موظف بإجمالي صافي {float(total_batch_net):,.2f} {base_curr}")
    return {
        "success": True, "message": f"تم اعتماد وصرف المسير المجمع لعدد {len(processed)} موظف بنجاح ",
        "processed_count": len(processed), "total_net": float(total_batch_net),
        "total_gross": float(total_batch_gross), "total_deductions": float(total_batch_deductions),
        "run_id": run_id, "month": month, "processed_records": processed,
    }
