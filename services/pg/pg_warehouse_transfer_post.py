# services/pg/pg_warehouse_transfer_post.py
# Warehouse stock transfers journal posting, IFRS reversal, and read-only reconciliation

import logging
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_sequences import get_next_sequence_number
from .pg_warehouse_accounts import sync_all_warehouses_accounts
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_WarehouseTransferPost")


def post_warehouse_transfer_journal(
    cur, transfer_ref, from_name, to_name, from_acc, to_acc, qty, u_cost,
    notes="", user_id=None, transfer_date=None
):
    """ترحيل قيد محاسبي مزدوج ومتوازن لمناقلة مخزنية بين مستودعين بدقة Decimal (0.0001)"""
    qty_dec = to_dec(qty)
    cost_dec = to_dec(u_cost)
    tot_amt = to_dec(qty_dec * cost_dec)
    if tot_amt <= DEC_0 or not from_acc or not to_acc or from_acc == to_acc:
        return None

    entry_date = clean_str(transfer_date) or today_str()
    assert_period_open(cur, entry_date)
    base_curr = resolve_base_currency(cur)
    dr_acc = resolve_leaf_account(cur, to_acc, base_curr)
    cr_acc = resolve_leaf_account(cur, from_acc, base_curr)
    if dr_acc == cr_acc:
        return None

    active_user = resolve_active_user_id(cur, user_id)
    jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
    jv_id = f"JV-{transfer_ref}"
    desc = f"مناقلة مخزنية ({transfer_ref}): من [{from_name}] إلى [{to_name}] ({qty_dec} وحدة)"

    cur.execute("""
        INSERT INTO journal_entries (
            id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency,
            exchange_rate, status, notes, created_by, created_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Transfer', %s, %s, %s, 'Posted', %s, %s, CURRENT_TIMESTAMP
        ) ON CONFLICT (entry_no) DO NOTHING;
    """, (jv_id, jv_no, entry_date, desc, dr_acc, cr_acc, tot_amt, tot_amt, tot_amt, transfer_ref, base_curr, Decimal('1.0000'), notes, active_user))

    cur.execute("SELECT id FROM journal_entries WHERE entry_no = %s LIMIT 1;", (jv_no,))
    row = cur.fetchone()
    act_id = row['id'] if row else jv_id
    cur.execute("SELECT COUNT(*) AS cnt FROM journal_entry_lines WHERE entry_id = %s;", (act_id,))
    if int((cur.fetchone() or {}).get('cnt') or 0) == 0:
        insert_sorted_journal_lines(cur, act_id, [
            (dr_acc, f"مدين - استلام مناقلة في [{to_name}] من [{from_name}]", tot_amt, DEC_0, tot_amt, DEC_0),
            (cr_acc, f"دائن - صرف مناقلة من [{from_name}] إلى [{to_name}]", DEC_0, tot_amt, DEC_0, tot_amt),
        ])

    refresh_chart_balances_atomic(cur)
    log_audit_event(
        'inventory', transfer_ref, 'WAREHOUSE_TRANSFER',
        new_values={'from': from_name, 'to': to_name, 'qty': str(qty_dec), 'amount': str(tot_amt), 'entry_no': jv_no},
        user_id=active_user, cur=cur,
    )
    return jv_no


def reverse_warehouse_transfer(payload):
    """عكس مناقلة مخزنية بحركتين وقيد عكسي متوازن (IFRS Immutability - No Hard Delete)"""
    data = payload.get("data") or payload
    transfer_ref = clean_str(data.get("transfer_ref") or data.get("ref_id") or data.get("id"))
    reason = clean_str(data.get("reason") or data.get("notes") or "")
    rev_date = clean_str(data.get("reversal_date") or data.get("date")) or today_str()
    if not transfer_ref:
        raise ValueError("الرقم المرجعي للمناقلة (transfer_ref) مطلوب للعكس")
    if not reason:
        raise ValueError("سبب عكس المناقلة المخزنية إلزامي لتوثيق القيد العكسي")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, rev_date)
        active_user = resolve_active_user_id(cur, data.get("user_id") or data.get("created_by"))

        cur.execute("""
            SELECT id FROM inventory_transactions
            WHERE reference_type = 'TRANSFER_REVERSAL' AND reference_id = %s LIMIT 1;
        """, (transfer_ref,))
        if cur.fetchone():
            raise ValueError(f"المناقلة المخزنية ({transfer_ref}) معكوسة مسبقاً ولا يمكن تكرار العكس")

        cur.execute("""
            SELECT id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost
            FROM inventory_transactions
            WHERE reference_type = 'TRANSFER' AND reference_id = %s
              AND transaction_type IN ('TRANSFER_OUT', 'TRANSFER_IN');
        """, (transfer_ref,))
        rows = cur.fetchall()
        out_row = next((r for r in rows if r["transaction_type"] == "TRANSFER_OUT"), None)
        in_row = next((r for r in rows if r["transaction_type"] == "TRANSFER_IN"), None)
        if not out_row or not in_row:
            raise ValueError(f"لم يتم العثور على حركات المناقلة الأصلية ({transfer_ref})")

        inv_id = in_row["inventory_id"]
        orig_from, orig_to = out_row["warehouse_id"], in_row["warehouse_id"]
        qty_dec = abs(to_dec(in_row["quantity"]))
        u_cost_dec = to_dec(in_row["unit_cost"])

        cur.execute("SELECT id, name, account_id, is_active FROM warehouses WHERE id IN (%s, %s);", (orig_from, orig_to))
        wh_info = {w["id"]: w for w in cur.fetchall()}
        if not wh_info.get(orig_from, {}).get("is_active", False):
            raise ValueError(f"لا يمكن عكس المناقلة: المستودع المستلم [{orig_from}] معطّل")

        cur.execute("SELECT id FROM inventory WHERE id = %s FOR UPDATE;", (inv_id,))
        cur.execute("""
            SELECT warehouse_id, quantity, reserved_qty, COALESCE(available_qty, quantity - reserved_qty) AS avail
            FROM warehouse_stock
            WHERE inventory_id = %s AND warehouse_id IN (%s, %s)
            ORDER BY warehouse_id ASC FOR UPDATE;
        """, (inv_id, orig_from, orig_to))
        ws_map = {r["warehouse_id"]: r for r in cur.fetchall()}
        to_avail = to_dec(ws_map.get(orig_to, {}).get("avail"))
        if to_avail < qty_dec:
            raise ValueError(f"الرصيد المتاح في [{wh_info[orig_to]['name']}] ({to_avail}) غير كافٍ لعكس المناقلة ({qty_dec})")

        cur.execute("UPDATE warehouse_stock SET quantity = quantity - %s, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (qty_dec, orig_to, inv_id))
        cur.execute("""
            INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
            VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP)
            ON CONFLICT (warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP;
        """, (f"WS-{inv_id}-{orig_from}", orig_from, inv_id, qty_dec))

        itxn_out = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at)
            VALUES (%s, %s, %s, 'TRANSFER_OUT', %s, %s, 'TRANSFER_REVERSAL', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (itxn_out, inv_id, orig_to, -qty_dec, u_cost_dec, transfer_ref, f"عكس مناقلة ({transfer_ref}) - {reason}", active_user, rev_date))

        itxn_in = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at)
            VALUES (%s, %s, %s, 'TRANSFER_IN', %s, %s, 'TRANSFER_REVERSAL', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (itxn_in, inv_id, orig_from, qty_dec, u_cost_dec, transfer_ref, f"عكس مناقلة ({transfer_ref}) - {reason}", active_user, rev_date))

        rev_jv_no = None
        cur.execute("SELECT id, entry_no, currency, exchange_rate, amount, base_amount FROM journal_entries WHERE ref_type = 'Transfer' AND ref_id = %s LIMIT 1;", (transfer_ref,))
        orig_jv = cur.fetchone()
        if orig_jv:
            cur.execute("SELECT account_id, debit, credit, debit_base, credit_base FROM journal_entry_lines WHERE entry_id = %s;", (orig_jv["id"],))
            orig_lines = cur.fetchall()
            rev_lines = [
                (ln["account_id"], f"عكس مناقلة {transfer_ref}: {reason}", to_dec(ln["credit"]), to_dec(ln["debit"]), to_dec(ln["credit_base"]), to_dec(ln["debit_base"]))
                for ln in orig_lines
            ]
            if rev_lines:
                rev_jv_id = generate_id("JV")
                rev_jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
                dr_id = next((x[0] for x in rev_lines if x[4] > DEC_0), rev_lines[0][0])
                cr_id = next((x[0] for x in rev_lines if x[5] > DEC_0), rev_lines[-1][0])
                amt_d, base_d = to_dec(orig_jv["amount"]), to_dec(orig_jv["base_amount"])
                cur.execute("""
                    INSERT INTO journal_entries (
                        id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                        amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'TransferReversal', %s, %s, %s, 'Posted', %s, %s);
                """, (rev_jv_id, rev_jv_no, rev_date, f"قيد عكسي لمناقلة مخزنية ({transfer_ref}) - {reason}", dr_id, cr_id, amt_d, amt_d, base_d, transfer_ref, orig_jv["currency"], to_dec(orig_jv["exchange_rate"]), reason, active_user))
                insert_sorted_journal_lines(cur, rev_jv_id, rev_lines)
                refresh_chart_balances_atomic(cur)

        log_audit_event('inventory', transfer_ref, 'TRANSFER_REVERSE', new_values={'transfer_ref': transfer_ref, 'qty': str(qty_dec), 'reversal_entry_no': rev_jv_no, 'reason': reason}, user_id=active_user, cur=cur)
        return {"success": True, "transfer_ref": transfer_ref, "reversal_entry_no": rev_jv_no, "quantity": qty_dec}


def reconcile_past_journal_lines_to_warehouses(cur, user_id=None):
    """فحص ومطابقة قرائية لربط قيود المشتريات بحسابات المستودعات دون تعديل مباشر للقيود المرحلة (IFRS)"""
    sync_all_warehouses_accounts(cur, user_id=user_id)
    cur.execute("SELECT id, code, account_id FROM warehouses WHERE account_id IS NOT NULL;")
    wh_map = {}
    for w in cur.fetchall():
        wh_map[w['id']] = w['account_id']
        if w.get('code'):
            wh_map[w['code']] = w['account_id']

    cur.execute("SELECT id, warehouse_id FROM purchases;")
    mismatches = []
    for p in cur.fetchall():
        target_acc = wh_map.get(p.get('warehouse_id'))
        if not target_acc:
            continue
        cur.execute("""
            SELECT je.entry_no, jel.account_id
            FROM journal_entries je
            JOIN journal_entry_lines jel ON je.id = jel.entry_id
            WHERE (je.ref_id = %s OR je.id = %s) AND je.ref_type IN ('Purchase', 'purchases') AND jel.debit > 0;
        """, (p['id'], f"JV-{p['id']}"))
        for ln in cur.fetchall():
            if ln['account_id'] != target_acc:
                mismatches.append({'purchase_id': p['id'], 'entry_no': ln['entry_no'], 'posted_acc': ln['account_id'], 'expected_acc': target_acc})

    refresh_chart_balances_atomic(cur)
    log_audit_event('system', 'COA_RECONCILE', 'RECONCILE_WAREHOUSES', new_values={'mismatched_lines': len(mismatches)}, user_id=user_id, cur=cur)
    return {"reconciled_purchases": 0, "mismatched_lines": mismatches}
