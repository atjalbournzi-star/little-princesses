# services/pg/pg_inventory_adjust_reverse.py
# IFRS-compliant reversal for inventory adjustments (wastage & gain) with Decimal precision

from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open


def reverse_inventory_adjustment(payload):
    """عكس تسوية جردية (عجز أو فائض) بحركة وقيد عكسي متوازن (IFRS Immutability)"""
    data = payload.get("data") or payload
    tx_id = clean_str(data.get("tx_id") or data.get("id"))
    reason = clean_str(data.get("reason") or data.get("notes") or "")
    rev_date = clean_str(data.get("reversal_date") or data.get("date")) or today_str()
    if not tx_id or not reason:
        raise ValueError("معرّف حركة التسوية (tx_id) وسبب العكس إلزاميان")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, rev_date)
        resolved_user = resolve_active_user_id(cur, data.get("user_id") or data.get("created_by"))

        cur.execute("SELECT id FROM inventory_transactions WHERE reference_type = 'ADJUSTMENT_REVERSAL' AND reference_id = %s LIMIT 1;", (tx_id,))
        if cur.fetchone():
            raise ValueError(f"التسوية الجردية ({tx_id}) معكوسة مسبقاً")

        cur.execute("""
            SELECT id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type
            FROM inventory_transactions WHERE id = %s LIMIT 1;
        """, (tx_id,))
        orig = cur.fetchone()
        if not orig or orig.get("reference_type") != "ADJUSTMENT" or orig.get("transaction_type") not in ("WASTAGE", "GAIN"):
            raise ValueError(f"لم يتم العثور على تسوية جردية صالحة للعكس: {tx_id}")

        inv_id, wh_id = orig["inventory_id"], orig["warehouse_id"]
        orig_qty = to_dec(orig["quantity"])
        rev_qty, abs_qty, u_cost = -orig_qty, abs(orig_qty), to_dec(orig["unit_cost"])

        cur.execute("SELECT id, quantity, COALESCE(available_qty, quantity - reserved_qty) AS avail FROM inventory WHERE id = %s FOR UPDATE;", (inv_id,))
        inv_r = cur.fetchone()
        cur.execute("SELECT id, quantity, COALESCE(available_qty, quantity - reserved_qty) AS avail FROM warehouse_stock WHERE warehouse_id = %s AND inventory_id = %s FOR UPDATE;", (wh_id, inv_id))
        ws_r = cur.fetchone()
        if rev_qty < DEC_0 and (to_dec(ws_r["avail"] if ws_r else 0) < abs_qty or to_dec(inv_r["avail"]) < abs_qty):
            raise ValueError("الرصيد المتاح غير كافٍ لعكس تسوية الفائض الجردي")

        cur.execute("UPDATE inventory SET quantity = quantity + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (rev_qty, inv_id))
        cur.execute("UPDATE warehouse_stock SET quantity = quantity + %s, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (rev_qty, wh_id, inv_id))

        rev_tx_id = get_next_sequence_number(cur, "INV-TXN", fallback_prefix="INV-TXN-")
        rev_tx_type = "WASTAGE_REVERSAL" if orig["transaction_type"] == "WASTAGE" else "GAIN_REVERSAL"
        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, 'ADJUSTMENT_REVERSAL', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (rev_tx_id, inv_id, wh_id, rev_tx_type, rev_qty, u_cost, tx_id, f"عكس تسوية {tx_id} - {reason}", resolved_user, rev_date))

        rev_jv_no = None
        cur.execute("SELECT id, currency, exchange_rate, amount, base_amount FROM journal_entries WHERE ref_type = 'Inventory_Adjustment' AND ref_id = %s LIMIT 1;", (tx_id,))
        orig_jv = cur.fetchone()
        if orig_jv:
            cur.execute("SELECT account_id, debit, credit, debit_base, credit_base FROM journal_entry_lines WHERE entry_id = %s;", (orig_jv["id"],))
            rev_lines = [
                (ln["account_id"], f"عكس تسوية {tx_id}: {reason}", to_dec(ln["credit"]), to_dec(ln["debit"]), to_dec(ln["credit_base"]), to_dec(ln["debit_base"]))
                for ln in cur.fetchall()
            ]
            if rev_lines:
                rev_jv_id = generate_id("JV")
                rev_jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
                dr_id = next((x[0] for x in rev_lines if x[4] > DEC_0), rev_lines[0][0])
                cr_id = next((x[0] for x in rev_lines if x[5] > DEC_0), rev_lines[-1][0])
                amt_d, base_d = to_dec(orig_jv["amount"]), to_dec(orig_jv["base_amount"])
                cur.execute("""
                    INSERT INTO journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Inventory_Adjustment_Reversal', %s, %s, %s, 'Posted', %s, %s);
                """, (rev_jv_id, rev_jv_no, rev_date, f"قيد عكسي لتسوية جردية ({tx_id}) - {reason}", dr_id, cr_id, amt_d, amt_d, base_d, tx_id, orig_jv["currency"], to_dec(orig_jv["exchange_rate"]), reason, resolved_user))
                insert_sorted_journal_lines(cur, rev_jv_id, rev_lines)
                refresh_chart_balances_atomic(cur)

        log_audit_event("inventory_transactions", rev_tx_id, "ADJUST_REVERSAL", new_values={"orig_tx_id": tx_id, "rev_tx_id": rev_tx_id, "reversal_entry_no": rev_jv_no, "reason": reason}, user_id=resolved_user, document_no=rev_tx_id, cur=cur)
        return {"success": True, "orig_tx_id": tx_id, "rev_tx_id": rev_tx_id, "reversal_entry_no": rev_jv_no, "reversed_qty": rev_qty}
