import logging
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import (
    resolve_exchange_rate, resolve_account_id, resolve_leaf_account, resolve_labor_liability_account,
)
from .pg_sequences import get_next_sequence_number
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_advances import settle_employee_advances_fifo
from .journal_lines_helper import post_journal_entry_atomic
from .pg_audit import get_active_user_context
from services.security import assert_period_open, assert_sufficient_cash_balance

logger = logging.getLogger("LittlePrincesses_PG_FactoryPayout")


def post_tailor_payout_voucher(payload):
    data = payload.get('data') or payload
    emp_name = clean_str(data.get('employee_name') or data.get('name'))
    emp_id = clean_str(data.get('employee_id') or data.get('emp_id'))
    commission_ids = data.get('commission_ids') or []
    account_id = clean_str(data.get('account_id') or 'ACC-101')
    payment_method = clean_str(data.get('payment_method') or 'Cash')
    deductions = to_dec(data.get('deductions') or 0)
    if deductions < DEC_0:
        raise ValueError("قيمة الاستقطاعات لا يمكن أن تكون سالبة")
    notes = clean_str(data.get('notes') or '')
    created_by = get_active_user_context() or clean_str(data.get('created_by') or 'المحاسب العام')
    payout_date = clean_str(data.get('date') or data.get('payment_date')) or today_str()

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, payout_date)
        if commission_ids:
            cur.execute("""
                SELECT prl.id, prl.production_order_id, prl.worker_id as employee_id, prl.worker_name as employee_name,
                       prl.stage_id as stage, (prl.piece_rate_amount * COALESCE(prl.pieces_count, 1)) as wage_amount,
                       COALESCE(prl.pieces_count, 1) as pieces_count,
                       COALESCE(po.production_order_no, prl.production_order_id, '-') as order_no,
                       COALESCE(po.product_name, 'فستان ملكي') as product_name,
                       COALESCE(po.child_name, 'الأميرة') as child_name
                FROM piece_rate_logs prl
                LEFT JOIN production_orders po ON (po.id = prl.production_order_id OR po.production_order_no = prl.production_order_id)
                WHERE prl.id = ANY(%s)
                  AND prl.paid_at IS NULL
                  AND (prl.payment_status IN ('Accrued', 'pending', 'Pending', 'معلق') OR prl.payment_status IS NULL)
                  AND (prl.qa_status ILIKE '%%pass%%' OR prl.qa_status ILIKE '%%approv%%')
                FOR UPDATE OF prl;
            """, (commission_ids,))
        else:
            cur.execute("""
                SELECT prl.id, prl.production_order_id, prl.worker_id as employee_id, prl.worker_name as employee_name,
                       prl.stage_id as stage, (prl.piece_rate_amount * COALESCE(prl.pieces_count, 1)) as wage_amount,
                       COALESCE(prl.pieces_count, 1) as pieces_count,
                       COALESCE(po.production_order_no, prl.production_order_id, '-') as order_no,
                       COALESCE(po.product_name, 'فستان ملكي') as product_name,
                       COALESCE(po.child_name, 'الأميرة') as child_name
                FROM piece_rate_logs prl
                LEFT JOIN production_orders po ON (po.id = prl.production_order_id OR po.production_order_no = prl.production_order_id)
                WHERE (prl.worker_name = %s OR prl.worker_id = %s)
                  AND prl.paid_at IS NULL
                  AND (prl.payment_status IN ('Accrued', 'pending', 'Pending', 'معلق') OR prl.payment_status IS NULL)
                  AND (prl.qa_status ILIKE '%%pass%%' OR prl.qa_status ILIKE '%%approv%%')
                FOR UPDATE OF prl;
            """, (emp_name, emp_id))

        unpaid_pieces = cur.fetchall()
        if not unpaid_pieces:
            return {"success": False, "message": "لا توجد قطع معتمدة معلقة جاهزة للصرف لهذا الخياط"}

        target_ids = [r['id'] for r in unpaid_pieces]
        gross_wage = sum((to_dec(r.get('wage_amount') or 0) for r in unpaid_pieces), DEC_0)
        total_pieces = sum(int(r.get('pieces_count') or 1) for r in unpaid_pieces)
        actual_emp_name = emp_name or unpaid_pieces[0]['employee_name']
        actual_emp_id = emp_id or unpaid_pieces[0].get('employee_id')

        custom_amount = to_dec(data.get('amount') or 0)
        if custom_amount > gross_wage:
            raise ValueError(
                f"المبلغ المحدد ({float(custom_amount):,.2f}) يتجاوز إجمالي القطع المقفلة المعتمدة ({float(gross_wage):,.2f})"
            )
        if DEC_0 < custom_amount < gross_wage:
            raise ValueError(
                f"مبلغ الصرف ({float(custom_amount):,.2f}) أقل من إجمالي القطع المحددة ({float(gross_wage):,.2f})؛ حدد القطع المطلوبة عبر commission_ids بدلاً من الصرف الجزئي"
            )
        gross = gross_wage
        net = to_dec(gross - deductions)
        if net < DEC_0:
            return {"success": False, "message": "صافي المبلغ المصروف لا يمكن أن يكون سالباً"}

        base_curr = resolve_base_currency(cur)
        currency = clean_str(data.get('currency') or base_curr)
        rate = to_dec(resolve_exchange_rate(cur, currency, 1.0))
        rate = rate if rate > DEC_0 else to_dec(1)
        base_gross = to_dec(gross * rate)
        base_deductions = to_dec(deductions * rate)
        base_net = to_dec(base_gross - base_deductions)

        credit_acc = resolve_leaf_account(cur, resolve_account_id(cur, account_id, 'ACC-101-1', currency=currency), currency)
        payable_acc = resolve_leaf_account(cur, resolve_labor_liability_account(cur, 'ACC-203'), currency)
        advance_acc = resolve_leaf_account(cur, resolve_account_id(cur, 'ACC-107', 'ACC-107'), currency)

        if net > DEC_0:
            assert_sufficient_cash_balance(cur, credit_acc, base_net)
        if deductions > DEC_0:
            settle_employee_advances_fifo(cur, actual_emp_id, actual_emp_name, deductions)

        pay_no = get_next_sequence_number(cur, 'PV', fallback_prefix='PV-')
        pay_id = pay_no
        pay_notes = f"صرف مستحقات عدد ({total_pieces}) قطعة منجزة للخياط: {actual_emp_name}. {notes}".strip()

        cur.execute("""
            INSERT INTO payments (
                id, payment_no, payment_type, date, amount, currency,
                exchange_rate, base_amount, party_name, payment_method, account_id, notes, status, created_at, target_account_id
            ) VALUES (%s, %s, 'Payment', %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', CURRENT_TIMESTAMP, %s);
        """, (pay_id, pay_no, payout_date, net, currency, rate, base_net, actual_emp_name, payment_method, credit_acc, pay_notes, payable_acc))

        jv_id = generate_id("JV")
        jv_no = f"JV-PAYOUT-{pay_no}"
        jv_lines = [
            (payable_acc, f"إقفال مستحقات ({total_pieces}) قطعة للخياط {actual_emp_name}", gross, DEC_0, base_gross, DEC_0),
        ]
        if net > DEC_0:
            jv_lines.append((credit_acc, f"صرف نقدي للخياط {actual_emp_name} سند {pay_no}", DEC_0, net, DEC_0, base_net))
        if deductions > DEC_0:
            jv_lines.append((advance_acc, f"خصم سلفة/جزاءات للخياط {actual_emp_name}", DEC_0, deductions, DEC_0, base_deductions))
        post_journal_entry_atomic(
            cur, entry_id=jv_id, entry_no=jv_no, entry_date=payout_date,
            description=f"قيد صرف وإقفال مستحقات الخياط: {actual_emp_name} بموجب سند {pay_no}",
            debit_account_id=payable_acc, credit_account_id=(credit_acc if net > DEC_0 else advance_acc),
            amount=gross, base_amount=base_gross,
            ref_type='TailorPayout', ref_id=pay_id, currency=currency, exchange_rate=rate, notes=pay_notes, lines=jv_lines,
        )
        refresh_chart_balances_atomic(cur)

        cur.execute("""
            UPDATE piece_rate_logs
            SET payment_status = 'paid', voucher_no = %s, paid_at = CURRENT_TIMESTAMP
            WHERE id = ANY(%s);
        """, (pay_no, target_ids))

        target_pos = [r['production_order_id'] for r in unpaid_pieces if r.get('production_order_id')]
        if target_pos:
            cur.execute("""
                UPDATE tailor_commissions
                SET status = 'Paid', payout_voucher_no = %s, paid_at = CURRENT_TIMESTAMP
                WHERE (employee_id = %s OR employee_name = %s) AND production_order_id = ANY(%s) AND status = 'Approved' AND paid_at IS NULL;
            """, (pay_no, actual_emp_id, actual_emp_name, target_pos))

        return {
            "success": True,
            "message": f"تم إصدار سند الصرف {pay_no} وترحيله محاسبياً بنجاح ",
            "voucher": {
                "id": pay_id,
                "voucher_no": pay_no,
                "entry_no": jv_no,
                "employee_name": actual_emp_name,
                "employee_id": actual_emp_id,
                "pieces_count": total_pieces,
                "gross_amount": float(gross),
                "deductions": float(deductions),
                "net_amount": float(net),
                "currency": currency,
                "account_id": credit_acc,
                "payment_method": payment_method,
                "date": payout_date,
                "created_by": created_by,
                "pieces": [
                    {
                        "id": p['id'],
                        "order_no": p.get('order_no'),
                        "product_name": p.get('product_name'),
                        "child_name": p.get('child_name'),
                        "stage": p.get('stage'),
                        "pieces_count": p.get('pieces_count') or 1,
                        "production_type": p.get('production_type') or 'custom',
                        "wage_amount": float(to_dec(p.get('wage_amount') or 0)),
                    } for p in unpaid_pieces
                ],
            },
        }
