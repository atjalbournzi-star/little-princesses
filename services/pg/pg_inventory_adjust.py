# services/pg/pg_inventory_adjust.py
# Inventory adjustments (wastage & gain) with Decimal (0.0001) precision and balanced GL posting

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_inventory_adjust_reverse import reverse_inventory_adjustment  # noqa: F401
from services.security import assert_period_open

_WASTAGE_TYPES = {"wastage", "loss", "shrinkage", "shortage", "deficit", "damage", "damaged", "out"}
_GAIN_TYPES = {"gain", "surplus", "excess", "overage", "in"}


def _resolve_adjustment_account(cur, adj_type, base_curr):
    """حل ديناميكي لحساب التسوية الجردية من chart_of_accounts دون أي حسابات ثابتة"""
    if adj_type == "wastage":
        cur.execute("""
            SELECT id FROM public.chart_of_accounts
            WHERE is_postable = TRUE AND is_active = TRUE
              AND (account_code LIKE '5%%' OR account_type IN ('مصروفات', 'تكلفة المبيعات', 'Expenses', 'COGS'))
            ORDER BY
              CASE
                WHEN account_name ILIKE '%%تالف%%' OR account_name ILIKE '%%هالك%%' OR account_name ILIKE '%%عجز%%' OR account_name ILIKE '%%فروقات%%' OR account_name ILIKE '%%تسوية%%' THEN 0
                WHEN account_category IN ('General_Expenses', 'COGS', 'Expenses') THEN 1
                ELSE 2
              END, level DESC, account_code ASC LIMIT 1;
        """)
    else:
        cur.execute("""
            SELECT id FROM public.chart_of_accounts
            WHERE is_postable = TRUE AND is_active = TRUE
              AND (account_code LIKE '4%%' OR account_type IN ('إيرادات', 'Revenue'))
            ORDER BY
              CASE
                WHEN account_name ILIKE '%%فائض%%' OR account_name ILIKE '%%تسوية%%' OR account_name ILIKE '%%فروقات%%' THEN 0
                WHEN account_category IN ('Other_Revenue', 'Revenue', 'Sales') THEN 1
                ELSE 2
              END, level DESC, account_code ASC LIMIT 1;
        """)
    row = cur.fetchone()
    if not row:
        raise ValueError("لا يوجد حساب تسوية جردية فعال في دليل الحسابات")
    return resolve_leaf_account(cur, row["id"], base_curr)


def adjust_inventory(payload):
    """تسجيل تسوية جردية للمخزون (عجز/هالك أو فائض) بدقة Decimal (0.0001) وقيد مزدوج متوازن"""
    data = payload.get("data") or payload
    raw_uid = clean_str(data.get("created_by") or data.get("user_id") or "")
    item_id = clean_str(data.get("item_id") or data.get("id"))
    item_name = clean_str(data.get("item_name") or data.get("name"))
    raw_type = clean_str(data.get("adj_type") or data.get("type") or "wastage").lower()
    if raw_type in _WASTAGE_TYPES:
        adj_type = "wastage"
    elif raw_type in _GAIN_TYPES:
        adj_type = "gain"
    else:
        raise ValueError(f"نوع التسوية الجردية غير صالح: {raw_type} (المقبول: wastage أو gain)")

    var_dec = to_dec(data.get("variance_qty") or data.get("qty") or 0)
    adj_date = clean_str(data.get("adj_date") or data.get("date") or data.get("entry_date")) or today_str()
    wh_raw = clean_str(data.get("warehouse_id") or data.get("warehouse") or "")
    reason = clean_str(data.get("reason") or data.get("notes") or ("إهلاك تالف وهالك أقمشة" if adj_type == "wastage" else "تسوية فائض جردي"))

    if var_dec <= DEC_0:
        raise ValueError("الكمية المراد تسويتها يجب أن تكون أكبر من الصفر")
    if not wh_raw:
        raise ValueError("يجب تحديد المستودع المستهدف للتسوية الجردية (warehouse_id)")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, adj_date)
        resolved_user = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)

        cur.execute("""
            SELECT id, name, item_code, quantity, reserved_qty, COALESCE(available_qty, quantity - reserved_qty) AS avail, unit_cost
            FROM inventory WHERE id = %s OR name = %s OR item_code = %s LIMIT 1 FOR UPDATE;
        """, (item_id, item_name or item_id, item_id))
        inv_row = cur.fetchone()
        if not inv_row:
            raise ValueError(f"لم يتم العثور على صنف المخزون: {item_name or item_id}")

        cur.execute("SELECT id, name, account_id, is_active FROM warehouses WHERE id = %s OR UPPER(code) = UPPER(%s) OR UPPER(name) = UPPER(%s) LIMIT 1;", (wh_raw, wh_raw, wh_raw))
        wh_row = cur.fetchone()
        if not wh_row:
            raise ValueError(f"المستودع المحدد غير موجود: {wh_raw}")
        if not wh_row.get("is_active", False):
            raise ValueError(f"المستودع [{wh_row['name']}] معطّل ولا يمكن تسجيل تسوية جردية عليه")

        warehouse_id = wh_row["id"]
        wh_acc = wh_row.get("account_id")
        if not wh_acc:
            from .pg_warehouse_accounts import create_or_link_warehouse_account
            wh_acc = create_or_link_warehouse_account(cur, warehouse_id, wh_row["name"], user_id=resolved_user)
        wh_acc = resolve_leaf_account(cur, wh_acc, base_curr)

        inv_id, actual_name = inv_row["id"], inv_row["name"]
        cur_q_dec, inv_avail_dec = to_dec(inv_row["quantity"]), to_dec(inv_row["avail"])
        u_cost_dec = to_dec(inv_row["unit_cost"])

        cur.execute("SELECT id, quantity, reserved_qty, COALESCE(available_qty, quantity - reserved_qty) AS avail FROM warehouse_stock WHERE warehouse_id = %s AND inventory_id = %s LIMIT 1 FOR UPDATE;", (warehouse_id, inv_id))
        ws_row = cur.fetchone()
        ws_qty_dec = to_dec(ws_row["quantity"]) if ws_row else DEC_0
        ws_avail_dec = to_dec(ws_row["avail"]) if ws_row else DEC_0

        if adj_type == "wastage":
            if ws_avail_dec < var_dec:
                raise ValueError(f"الكمية المتاحة في مستودع [{wh_row['name']}] ({ws_avail_dec}) أقل من كمية التسوية المطلوبة ({var_dec})")
            if inv_avail_dec < var_dec:
                raise ValueError(f"الكمية الإجمالية المتاحة للصنف ({inv_avail_dec}) أقل من كمية التسوية المطلوبة ({var_dec})")
            new_q_dec, new_ws_dec, change_qty, tx_type = to_dec(cur_q_dec - var_dec), to_dec(ws_qty_dec - var_dec), -var_dec, "WASTAGE"
        else:
            new_q_dec, new_ws_dec, change_qty, tx_type = to_dec(cur_q_dec + var_dec), to_dec(ws_qty_dec + var_dec), var_dec, "GAIN"

        new_total_val = to_dec(new_q_dec * u_cost_dec)
        adj_amt_dec = to_dec(var_dec * u_cost_dec)

        cur.execute("UPDATE inventory SET quantity = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_q_dec, inv_id))
        cur.execute("""
            INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
            VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP)
            ON CONFLICT (warehouse_id, inventory_id) DO UPDATE SET quantity = %s, updated_at = CURRENT_TIMESTAMP;
        """, (f"WS-{inv_id}-{warehouse_id}", warehouse_id, inv_id, new_ws_dec, new_ws_dec))

        tx_id = get_next_sequence_number(cur, "INV-TXN", fallback_prefix="INV-TXN-")
        cur.execute("""
            INSERT INTO inventory_transactions (
                id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, 'ADJUSTMENT', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (tx_id, inv_id, warehouse_id, tx_type, change_qty, u_cost_dec, inv_id, reason, resolved_user, adj_date))

        entry_no = None
        if adj_amt_dec > DEC_0 and wh_acc:
            jv_id = generate_id("JV")
            entry_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
            counter_acc = _resolve_adjustment_account(cur, adj_type, base_curr)
            if adj_type == "wastage":
                debit_acc, credit_acc = counter_acc, wh_acc
                jv_desc = f"إهلاك تالف وهالك أقمشة: {actual_name} ({var_dec}) - {reason}"
                l1_desc, l2_desc = f"إهلاك تالف خامات: {actual_name}", f"تخفيض مخزون [{wh_row['name']}]: {actual_name}"
            else:
                debit_acc, credit_acc = wh_acc, counter_acc
                jv_desc = f"تسوية فائض جردي: {actual_name} ({var_dec}) - {reason}"
                l1_desc, l2_desc = f"إضافة فائض لمخزون [{wh_row['name']}]: {actual_name}", f"أرباح تسوية جردية: {actual_name}"

            cur.execute("""
                INSERT INTO journal_entries (
                    id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                    amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Inventory_Adjustment', %s, %s, %s, 'Posted', %s, %s);
            """, (jv_id, entry_no, adj_date, jv_desc, debit_acc, credit_acc, adj_amt_dec, adj_amt_dec, adj_amt_dec, tx_id, base_curr, Decimal("1.0000"), reason, resolved_user))
            insert_sorted_journal_lines(cur, jv_id, [
                (debit_acc, l1_desc, adj_amt_dec, DEC_0, adj_amt_dec, DEC_0),
                (credit_acc, l2_desc, DEC_0, adj_amt_dec, DEC_0, adj_amt_dec),
            ])
            refresh_chart_balances_atomic(cur)

        log_audit_event("inventory_transactions", tx_id, "ADJUST", new_values={"tx_id": tx_id, "item": actual_name, "warehouse_id": warehouse_id, "type": adj_type, "qty": str(change_qty), "new_qty": str(new_q_dec), "entry_no": entry_no}, user_id=resolved_user, document_no=tx_id, details=f"تسوية مخزون {actual_name} في [{wh_row['name']}] ({tx_type})", cur=cur)
        return {
            "success": True, "status": "success", "item_id": inv_id, "item_name": actual_name,
            "warehouse_id": warehouse_id, "warehouse_name": wh_row["name"], "adj_type": adj_type,
            "variance_qty": var_dec, "new_qty": new_q_dec, "new_total": new_total_val,
            "unit_cost": u_cost_dec, "adj_amount": adj_amt_dec, "tx_id": tx_id, "journal_entry_no": entry_no,
            "message": f"تم ترحيل قيد التسوية الجردية لـ ({actual_name}) بنجاح ",
        }
