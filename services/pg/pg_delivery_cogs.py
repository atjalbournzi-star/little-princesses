# services/pg/pg_delivery_cogs.py
# Automatic COGS journal recording and hierarchical account balance cascade
# Architectural Standards: Strictly < 220 lines per file

import logging
import uuid
from .db_pool import clean_num, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .journal_lines_helper import insert_sorted_journal_lines, post_journal_entry_atomic
from .chart_balance_cascade import cascade_account_balances, refresh_chart_balances_atomic
from .domain_predicates import is_posted_status
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_DeliveryCOGS")


def record_delivery_cogs(cur, real_order_id, order_no, cust_name=None, child_name=None):
    """IAS 2: استبعاد رصيد أمر التشغيل من WIP (105.05) وتحميله على تكلفة البضاعة المباعة (ACC-504)"""
    from .pg_wip_accounting import clear_wip_to_cogs
    cur.execute("""
        SELECT j.id, j.entry_no, j.amount
        FROM journal_entries j
        WHERE (j.ref_id = %s OR j.ref_id = %s OR j.id LIKE %s OR j.entry_no LIKE %s)
          AND j.ref_type = 'ProductionCOGS' AND j.status = 'Posted'
        LIMIT 1;
    """, (real_order_id, order_no, f"%{order_no}%", f"%{order_no}%"))
    existing_cogs = cur.fetchone()
    if existing_cogs:
        logger.info(f"COGS already recorded for order {order_no} via {existing_cogs['entry_no']} - skipping duplicate.")
        return {"cogs_amount": clean_num(existing_cogs['amount']), "entry_no": existing_cogs['entry_no'], "already_recorded": True}

    res = clear_wip_to_cogs(cur, real_order_id, order_no, cust_name, child_name)
    logger.info(f"IAS 2 WIP Cleared to COGS for order {order_no}: {res}")
    return res


def reverse_delivery_cogs(cur, real_order_id, order_no):
    """عكس قيد تكلفة البضاعة المباعة عند إلغاء التسليم وفق معايير IFRS والدرع 2"""
    jv_cogs_no = f"JV-COGS-{order_no}"
    cur.execute("""
        SELECT id, entry_no, entry_date, amount, debit_account_id, credit_account_id, currency, status
        FROM journal_entries
        WHERE (ref_type = 'ProductionCOGS' AND ref_id IN (%s, %s))
           OR id = %s OR entry_no = %s
        ORDER BY CASE WHEN status = 'Posted' THEN 0 ELSE 1 END, created_at DESC
        LIMIT 1 FOR UPDATE;
    """, (real_order_id, order_no, jv_cogs_no, jv_cogs_no))
    c_row = cur.fetchone()
    if not c_row:
        return None

    if is_posted_status(c_row):
        assert_period_open(cur, c_row.get('entry_date'))
        assert_period_open(cur, None)
        orig_no = c_row.get('entry_no') or jv_cogs_no
        rev_no = f"REV-{orig_no}"
        cur.execute("SELECT 1 FROM journal_entries WHERE entry_no = %s LIMIT 1;", (rev_no,))
        if cur.fetchone():
            rev_no = f"REV-{orig_no}-{uuid.uuid4().hex[:4].upper()}"

        amt_dec = to_dec(c_row['amount'])
        curr = c_row.get('currency') or resolve_base_currency(cur)
        rev_id = generate_id("JV")
        cur.execute("SELECT account_id, line_description, debit, credit, debit_base, credit_base FROM journal_entry_lines WHERE entry_id = %s;", (c_row['id'],))
        orig_lines = cur.fetchall() or []

        if orig_lines:
            rev_lines = [
                (ol['account_id'], f"عكس - {ol.get('line_description') or order_no}",
                 to_dec(ol['credit']), to_dec(ol['debit']), to_dec(ol['credit_base']), to_dec(ol['debit_base']))
                for ol in orig_lines
            ]
        elif amt_dec > DEC_0:
            rev_lines = [
                (c_row['credit_account_id'], f"مدين - عكس تكلفة COGS للطلب {order_no}", amt_dec, DEC_0, amt_dec, DEC_0),
                (c_row['debit_account_id'], f"دائن - عكس تكلفة COGS للطلب {order_no}", DEC_0, amt_dec, DEC_0, amt_dec),
            ]
        else:
            rev_lines = []
        post_journal_entry_atomic(
            cur, entry_id=rev_id, entry_no=rev_no, description=f"عكس قيد تكلفة البضاعة المباعة للطلب {order_no}",
            debit_account_id=c_row['credit_account_id'], credit_account_id=c_row['debit_account_id'],
            amount=amt_dec, base_amount=amt_dec, ref_type='ProductionCOGS_Reversal', ref_id=real_order_id,
            currency=curr, notes=f"عكس {orig_no}", lines=rev_lines,
        )

        cur.execute("UPDATE journal_entries SET status = 'Reversed' WHERE id = %s;", (c_row['id'],))
        cur.execute("""
            UPDATE production_orders
            SET wip_cleared_amount = GREATEST(0.0, COALESCE(wip_cleared_amount, 0.0) - %s),
                updated_at = CURRENT_TIMESTAMP
            WHERE order_id = %s OR id = %s OR production_order_no = %s OR production_order_no = 'PO-' || %s;
        """, (amt_dec, real_order_id, real_order_id, order_no, order_no))
        return rev_no
    elif c_row['status'] == 'Draft':
        cur.execute("DELETE FROM journal_entry_lines WHERE entry_id = %s;", (c_row['id'],))
        cur.execute("DELETE FROM journal_entries WHERE id = %s;", (c_row['id'],))
    return None
