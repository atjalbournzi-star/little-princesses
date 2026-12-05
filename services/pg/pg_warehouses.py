# services/pg/pg_warehouses.py
# Multi-Warehouse Engine: Warehouses master, stock distribution, and atomic transfers

import logging
from .db_pool import get_db_cursor, clean_str, execute_query, today_str
from .decimal_math import DEC_0, to_dec
from .pg_sequences import get_next_sequence_number
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_Warehouses")


def _resolve_first_active_warehouse(cur):
    cur.execute("SELECT id FROM warehouses WHERE is_active = TRUE ORDER BY created_at ASC, id ASC LIMIT 1;")
    row = cur.fetchone()
    return row['id'] if row else ""


def normalize_warehouse_id(val, default=None):
    """مطابقة معرّف المستودع ديناميكياً من جدول warehouses دون تثبيت أكواد مستودعات"""
    clean = clean_str(val).strip()
    try:
        with get_db_cursor(commit=False) as cur:
            if not clean:
                return _resolve_first_active_warehouse(cur) if default is None else default
            cur.execute("SELECT id FROM warehouses WHERE id = %s OR UPPER(code) = UPPER(%s) OR UPPER(name) = UPPER(%s) LIMIT 1;", (clean, clean, clean))
            row = cur.fetchone()
            if row:
                return row['id']
            cur.execute("SELECT id FROM warehouses WHERE name ILIKE %s OR code ILIKE %s ORDER BY is_active DESC, id ASC LIMIT 1;", (f"%{clean}%", f"%{clean}%"))
            row = cur.fetchone()
            if row:
                return row['id']
            return _resolve_first_active_warehouse(cur) if default is None else default
    except Exception as ex:
        logger.warning(f"Dynamic warehouse normalization note: {ex}")
    return "" if default is None else default


_warehouses_schema_ensured = True


def ensure_warehouses_schema():
    """Runtime DDL disabled (No Runtime DDL). Schema is managed by numbered migrations."""
    return None


def get_warehouses(payload=None):
    """استرجاع قائمة المستودعات النشطة أو الكل مع إحصائيات الأصناف والحسابات المرتبطة"""
    from .ref_cache import get_cached_ref
    inc_inactive = bool(payload and (payload.get('all') or payload.get('include_inactive')))
    cache_key = f"warehouses:{'all' if inc_inactive else 'active'}"

    def _load():
        where_clause = "" if inc_inactive else "WHERE w.is_active = TRUE"
        query = f"""
            SELECT w.id, w.code, w.name, w.location, w.is_active, w.account_id,
                   coa.account_code, coa.account_name,
                   COALESCE(COUNT(ws.inventory_id), 0) as items_count,
                   COALESCE(SUM(ws.quantity), 0) as total_units
            FROM warehouses w
            LEFT JOIN chart_of_accounts coa ON w.account_id = coa.id
            LEFT JOIN warehouse_stock ws ON w.id = ws.warehouse_id AND ws.quantity > 0
            {where_clause}
            GROUP BY w.id, w.code, w.name, w.location, w.is_active, w.account_id, coa.account_code, coa.account_name
            ORDER BY w.created_at ASC, w.code ASC;
        """
        rows = execute_query(query, fetch_all=True) or []
        for r in rows:
            r["total_units"] = to_dec(r["total_units"])
            r["items_count"] = int(r["items_count"] or 0)
        return rows
    return get_cached_ref(cache_key, _load, ttl=180)


def get_item_stock_by_warehouse(inventory_id):
    """جلب توزيع رصيد مادة معينة عبر جميع المستودعات"""
    query = """
        SELECT w.id as warehouse_id, w.code as warehouse_code, w.name as warehouse_name,
               COALESCE(ws.quantity, 0) as quantity,
               COALESCE(ws.reserved_qty, 0) as reserved_qty,
               COALESCE(ws.available_qty, ws.quantity - COALESCE(ws.reserved_qty, 0), 0) as available_qty
        FROM warehouses w
        LEFT JOIN warehouse_stock ws ON w.id = ws.warehouse_id AND ws.inventory_id = %s
        WHERE w.is_active = TRUE
        ORDER BY w.code ASC;
    """
    rows = execute_query(query, (inventory_id,), fetch_all=True) or []
    for r in rows:
        r["quantity"] = to_dec(r["quantity"])
        r["reserved_qty"] = to_dec(r["reserved_qty"])
        r["available_qty"] = to_dec(r["available_qty"])
    return rows


from .pg_warehouses_write import (
    add_warehouse, update_warehouse, toggle_warehouse_status, delete_warehouse_if_empty
)  # noqa: F401
from .pg_warehouse_transfer_post import reverse_warehouse_transfer  # noqa: F401


def transfer_warehouse_stock(payload):
    """تنفيذ مناقلة مخزنية ذرية بين مستودعين بدقة Decimal (0.0001) وقفل Deadlock-free وفحص الفترة"""
    data = payload.get("data") or payload
    item_id = clean_str(data.get("inventory_id") or data.get("item_id") or data.get("id"))
    item_name = clean_str(data.get("item_name") or data.get("name"))
    raw_from = clean_str(data.get("from_warehouse_id") or data.get("from_warehouse") or data.get("from_location") or "")
    raw_to = clean_str(data.get("to_warehouse_id") or data.get("to_warehouse") or data.get("to_location") or "")
    if not raw_from or not raw_to:
        raise ValueError("يجب تحديد مستودع المصدر ومستودع الوجهة صراحةً لإجراء المناقلة")

    from_wh = normalize_warehouse_id(raw_from, default="")
    to_wh = normalize_warehouse_id(raw_to, default="")
    if not from_wh or not to_wh:
        raise ValueError("مستودع المصدر أو الوجهة غير صالح أو غير موجود")
    if from_wh == to_wh:
        raise ValueError("لا يمكن إجراء مناقلة مخزنية لنفس المستودع")

    qty_dec = to_dec(data.get("quantity") or data.get("qty") or 0)
    if qty_dec <= DEC_0:
        raise ValueError("الكمية المراد نقلها يجب أن تكون أكبر من الصفر")

    transfer_date = clean_str(data.get("transfer_date") or data.get("date") or data.get("entry_date")) or today_str()
    notes = clean_str(data.get("notes") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, transfer_date)

        cur.execute("SELECT id, name, account_id, is_active FROM warehouses WHERE id IN (%s, %s);", (from_wh, to_wh))
        wh_rows = {w['id']: w for w in cur.fetchall()}
        if from_wh not in wh_rows or to_wh not in wh_rows:
            raise ValueError("تعذر التحقق من بيانات مستودع المصدر أو الوجهة")
        if not wh_rows[from_wh].get('is_active', False):
            raise ValueError(f"مستودع المصدر [{wh_rows[from_wh]['name']}] معطّل ولا يمكن الصرف منه")
        if not wh_rows[to_wh].get('is_active', False):
            raise ValueError(f"مستودع الوجهة [{wh_rows[to_wh]['name']}] معطّل ولا يمكن التوريد إليه")

        from_name, to_name = wh_rows[from_wh]['name'], wh_rows[to_wh]['name']

        cur.execute("SELECT id, name, unit, unit_cost, quantity FROM inventory WHERE id = %s OR name = %s OR item_code = %s LIMIT 1 FOR UPDATE;", (item_id, item_name or item_id, item_id))
        inv = cur.fetchone()
        if not inv:
            raise ValueError(f"لم يتم العثور على الصنف المخزني: {item_name or item_id}")

        inv_id, actual_name, unit = inv["id"], inv["name"], inv.get("unit") or "متر"
        u_cost_dec = to_dec(inv.get("unit_cost"))

        # Lock both warehouse_stock rows in deterministic sorted order to prevent deadlocks
        cur.execute("""
            SELECT id, warehouse_id, quantity, reserved_qty, COALESCE(available_qty, quantity - reserved_qty) AS avail
            FROM warehouse_stock
            WHERE inventory_id = %s AND warehouse_id IN (%s, %s)
            ORDER BY warehouse_id ASC FOR UPDATE;
        """, (inv_id, from_wh, to_wh))
        ws_locked = {r["warehouse_id"]: r for r in cur.fetchall()}
        src_stock = ws_locked.get(from_wh)
        src_avail = to_dec(src_stock["avail"]) if src_stock else DEC_0
        if not src_stock or src_avail < qty_dec:
            raise ValueError(f"الرصيد المتاح في {from_name} ({src_avail} {unit}) غير كافٍ لنقل {qty_dec} {unit}")

        transfer_ref = get_next_sequence_number(cur, 'TRF', fallback_prefix='TRF-')

        from .pg_warehouse_accounts import create_or_link_warehouse_account
        from .pg_audit import resolve_active_user_id
        active_user = resolve_active_user_id(cur, data.get("user_id") or data.get("created_by"))
        from_acc = wh_rows[from_wh].get('account_id') or create_or_link_warehouse_account(cur, from_wh, from_name, user_id=active_user)
        to_acc = wh_rows[to_wh].get('account_id') or create_or_link_warehouse_account(cur, to_wh, to_name, user_id=active_user)

        cur.execute("UPDATE warehouse_stock SET quantity = quantity - %s, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id = %s AND inventory_id = %s;", (qty_dec, from_wh, inv_id))

        itxn_out = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at)
            VALUES (%s, %s, %s, 'TRANSFER_OUT', %s, %s, 'TRANSFER', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (itxn_out, inv_id, from_wh, -qty_dec, u_cost_dec, transfer_ref, f"مناقلة مخزنية صادرة إلى [{to_name}] | {notes}".strip(" |"), active_user, transfer_date))

        cur.execute("""
            INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
            VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP)
            ON CONFLICT (warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP;
        """, (f"WS-{inv_id}-{to_wh}", to_wh, inv_id, qty_dec))

        itxn_in = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by, transaction_date, created_at)
            VALUES (%s, %s, %s, 'TRANSFER_IN', %s, %s, 'TRANSFER', %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """, (itxn_in, inv_id, to_wh, qty_dec, u_cost_dec, transfer_ref, f"مناقلة مخزنية واردة من [{from_name}] | {notes}".strip(" |"), active_user, transfer_date))

        from .pg_warehouse_transfer_post import post_warehouse_transfer_journal
        jv_no = post_warehouse_transfer_journal(cur, transfer_ref, from_name, to_name, from_acc, to_acc, qty_dec, u_cost_dec, notes, active_user, transfer_date=transfer_date)

        from .ref_cache import invalidate_ref
        invalidate_ref('warehouses:')
        return {
            "success": True, "status": "success", "transfer_ref": transfer_ref, "journal_entry_no": jv_no,
            "item_id": inv_id, "item_name": actual_name, "from_warehouse": from_wh, "from_warehouse_name": from_name,
            "to_warehouse": to_wh, "to_warehouse_name": to_name, "quantity": qty_dec, "unit": unit,
            "transfer_date": transfer_date,
            "message": f"تمت مناقلة {qty_dec} {unit} من [{from_name}] إلى [{to_name}] وترحيل قيد اليومية بنجاح ",
        }
