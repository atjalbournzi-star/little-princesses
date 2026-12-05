# services/pg/pg_vouchers_reverse.py
# Reversal operations and audit trail logging for financial vouchers (Decimal & IFRS compliant)

import uuid
from .db_pool import get_db_cursor, clean_str, generate_id
from .pg_financial_sync import sync_customer_order_from_voucher
from .pg_purchase_settlement import sync_purchase_payment_status
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import insert_sorted_journal_lines
from .account_resolver import resolve_cash_account_by_currency, resolve_receivables_account
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from services.security import assert_period_open


def reverse_voucher(payload):
    """إلغاء السند المالي وتوليد قيد عكسي متزن بدقة Decimal وحفظ الأثر في سجل التدقيق"""
    data = payload.get('data') or payload
    v_id = clean_str(data.get('id') or data.get('voucher_no') or data.get('v_no'))
    reason = clean_str(data.get('reason') or 'إلغاء السند بطلب المحاسب')
    raw_uid = clean_str(data.get('reversed_by') or data.get('user_id') or '')
    if not v_id:
        return {"success": False, "error": "المعرف المطلوب للإلغاء غير محدد"}

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, None)
        resolved_user = resolve_active_user_id(cur, raw_uid)
        cur.execute("SELECT * FROM payments WHERE id = %s OR payment_no = %s LIMIT 1 FOR UPDATE;", (v_id, v_id))
        p_row = cur.fetchone()
        p_id_ref = p_row['id'] if p_row else v_id
        p_no_ref = (p_row.get('payment_no') or p_id_ref) if p_row else v_id
        cur.execute("""
            SELECT * FROM journal_entries
            WHERE id IN (%s, %s) OR entry_no IN (%s, %s, %s) OR ref_id IN (%s, %s)
            LIMIT 1 FOR UPDATE;
        """, (v_id, f"JV-{p_id_ref}", v_id, f"AUTO-VCH-{p_no_ref}", f"JV-{p_no_ref}", p_id_ref, p_no_ref))
        j_row = cur.fetchone()

        if not p_row and not j_row:
            return {"success": False, "error": "لم يتم العثور على السند المالي أو القيد المقترن"}

        status = (p_row.get('status') if p_row else j_row.get('status')) or ''
        if status.lower() == 'reversed':
            return {"success": False, "error": "هذا السند تم إلغاؤه مسبقاً بقيد عكسي"}

        orig_date = (p_row.get('date') if p_row else j_row.get('entry_date'))
        assert_period_open(cur, orig_date)

        amt_dec = to_dec((p_row.get('amount') if p_row else j_row.get('amount')) or 0)
        curr = clean_str((p_row.get('currency') if p_row else j_row.get('currency')) or resolve_base_currency(cur))
        rate_dec = to_dec((p_row.get('exchange_rate') if p_row else j_row.get('exchange_rate')) or 1)
        rate_dec = rate_dec if rate_dec > DEC_0 else to_dec(1)
        base_dec = to_dec((p_row.get('base_amount') if p_row else j_row.get('base_amount')) or (amt_dec * rate_dec))
        v_no = clean_str((p_row.get('payment_no') if p_row else j_row.get('entry_no')).replace('AUTO-VCH-', ''))
        rev_entry_no = f"REV-{v_no}"
        cur.execute("SELECT 1 FROM journal_entries WHERE entry_no = %s LIMIT 1;", (rev_entry_no,))
        if cur.fetchone():
            rev_entry_no = f"REV-{v_no}-{uuid.uuid4().hex[:4].upper()}"

        if p_row:
            cur.execute("""
                UPDATE payments
                SET status = 'reversed', reversed_by = %s, reversed_at = CURRENT_TIMESTAMP,
                    reversal_reason = %s, reversal_entry_id = %s, notes = COALESCE(notes, '') || %s
                WHERE id = %s;
            """, (resolved_user, reason, rev_entry_no, f" | [ملغى بقيد عكسي {rev_entry_no}: {reason}]", p_row['id']))
            if amt_dec > DEC_0 and p_row.get('payment_type') == 'Receipt' and p_row.get('customer_id'):
                cur.execute("UPDATE customers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_dec, p_row['customer_id']))
                sync_customer_order_from_voucher(cur, p_row['customer_id'])
            elif amt_dec > DEC_0 and p_row.get('payment_type') == 'Payment' and p_row.get('supplier_id'):
                cur.execute("UPDATE suppliers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_dec, p_row['supplier_id']))
                if p_row.get('invoice_id'):
                    sync_purchase_payment_status(cur, p_row['invoice_id'])

        if j_row:
            cur.execute("UPDATE journal_entries SET status = 'Reversed', notes = COALESCE(notes, '') || %s WHERE id = %s;", (f" | [ملغى بقيد عكسي {rev_entry_no}: {reason}]", j_row['id']))

        deb_acc = (p_row.get('account_id') if p_row and p_row.get('payment_type') == 'Receipt' else (p_row.get('target_account_id') if p_row else j_row.get('debit_account_id'))) or resolve_cash_account_by_currency(cur, curr)
        crd_acc = (p_row.get('target_account_id') if p_row and p_row.get('payment_type') == 'Receipt' else (p_row.get('account_id') if p_row else j_row.get('credit_account_id'))) or resolve_receivables_account(cur)

        rev_id = generate_id("JV")
        cur.execute("""
            INSERT INTO journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                                        amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by)
            VALUES (%s, %s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, 'Reversal', %s, %s, %s, 'Posted', %s, %s);
        """, (rev_id, rev_entry_no, f"قيد عكسي لإلغاء السند {v_no}: {reason}", crd_acc, deb_acc, amt_dec, amt_dec, base_dec, p_id_ref, curr, rate_dec, f"إلغاء سند {v_no} - {reason}", resolved_user))

        insert_sorted_journal_lines(cur, rev_id, [
            (crd_acc, f"مدين - قيد عكسي لسند {v_no} ({reason})", amt_dec, DEC_0, base_dec, DEC_0),
            (deb_acc, f"دائن - قيد عكسي لسند {v_no} ({reason})", DEC_0, amt_dec, DEC_0, base_dec),
        ])
        refresh_chart_balances_atomic(cur)

        log_audit_event(entity_type='payments', entity_id=v_no, action='REVERSE',
            old_values={'payment_no': v_no, 'amount': float(amt_dec), 'status': 'Confirmed'},
            new_values={'payment_no': v_no, 'status': 'reversed', 'reversal_entry_no': rev_entry_no, 'reversed_by': resolved_user},
            user_id=resolved_user, document_no=v_no, details=f"إلغاء السند {v_no} بقيد عكسي {rev_entry_no}: {reason}", cur=cur)

        return {"success": True, "status": "reversed", "reversal_entry_no": rev_entry_no, "voucher_no": v_no, "message": f"تم إلغاء السند {v_no} وتوليد القيد العكسي {rev_entry_no} بنجاح "}
