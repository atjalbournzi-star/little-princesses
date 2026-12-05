# services/pg/pg_inventory.py
# Materials and fabrics inventory stock management, updates, movements, and deletion

from .db_pool import get_db_cursor, clean_str, generate_id, execute_query, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_exchange_rate, normalize_currency_code
from .pg_inventory_adjust import adjust_inventory, reverse_inventory_adjustment  # noqa: F401
from .uom_service import convert_uom, normalize_uom
from services.security import assert_period_open


def get_inventory(params=None):
    """استرجاع أرصدة مخزون الخامات والأقمشة وتكاليفها مع دعم المستودعات المتعددة"""
    params = params or {}
    raw_wh = clean_str(params.get('warehouse_id') or params.get('warehouse') or params.get('location') or '')
    from .pg_warehouses import normalize_warehouse_id
    wh_filter = normalize_warehouse_id(raw_wh, default='') if raw_wh and raw_wh not in ('الكل', 'ALL', 'all') else ''

    if wh_filter:
        query = """
            SELECT i.id, i.item_code, i.name, i.name as item_name, i.type, i.category, i.unit,
                   COALESCE(i.item_type, 'raw_material') as item_type, i.image_url, COALESCE(i.selling_price, 0.0) as selling_price,
                   i.style_code, i.season_collection, i.care_notes,
                   COALESCE(ws.quantity, 0.0) as quantity, COALESCE(ws.quantity, 0.0) as qty, COALESCE(ws.quantity, 0.0) as current_balance,
                   COALESCE(ws.reserved_qty, 0.0) as reserved_qty, COALESCE(ws.available_qty, ws.quantity - COALESCE(ws.reserved_qty, 0), 0.0) as available_qty,
                   COALESCE(i.min_limit, 5.0) as min_limit, i.min_limit as reorder_level, COALESCE(i.unit_cost, 0.0) as unit_cost, i.unit_cost as avg_cost,
                   COALESCE(ws.quantity, 0.0) * COALESCE(i.unit_cost, 0.0) as total_value, i.currency,
                   COALESCE(s.name, 'مورد عام') as supplier, i.supplier_id, w.name as location, w.id as warehouse_id,
                   COALESCE(i.status, 'Available') as status, i.created_at, i.updated_at
            FROM inventory i
            LEFT JOIN warehouse_stock ws ON i.id = ws.inventory_id AND ws.warehouse_id = %s
            LEFT JOIN warehouses w ON w.id = %s
            LEFT JOIN suppliers s ON i.supplier_id = s.id
            ORDER BY i.name ASC;
        """
        rows = execute_query(query, (wh_filter, wh_filter), fetch_all=True) or []
    else:
        query = """
            SELECT i.id, i.item_code, i.name, i.name as item_name, i.type, i.category, i.unit,
                   COALESCE(i.item_type, 'raw_material') as item_type, i.image_url, COALESCE(i.selling_price, 0.0) as selling_price,
                   i.style_code, i.season_collection, i.care_notes,
                   i.quantity, i.quantity as qty, i.quantity as quantity_meters, i.quantity as current_balance,
                   COALESCE(i.reserved_qty, 0) as reserved_qty, COALESCE(i.available_qty, i.quantity - COALESCE(i.reserved_qty, 0), i.quantity) as available_qty,
                   COALESCE(i.min_limit, 5.0) as min_limit, i.min_limit as reorder_level, COALESCE(i.unit_cost, 0.0) as unit_cost, i.unit_cost as avg_cost,
                   i.unit_cost as cost, i.unit_cost as cost_per_meter, i.unit_cost as cost_per_unit,
                   COALESCE(i.quantity, 0.0) * COALESCE(i.unit_cost, 0.0) as total_value, i.currency,
                   COALESCE(s.name, i.supplier_id, 'مورد عام') as supplier, i.supplier_id, i.location,
                   COALESCE(i.status, 'Available') as status, i.created_at, i.updated_at
            FROM inventory i
            LEFT JOIN suppliers s ON i.supplier_id = s.id
            ORDER BY i.name ASC;
        """
        rows = execute_query(query, fetch_all=True) or []

    ws_all = execute_query("""
        SELECT ws.warehouse_id, ws.inventory_id, ws.quantity, ws.reserved_qty,
               COALESCE(ws.available_qty, ws.quantity - COALESCE(ws.reserved_qty, 0)) as available_qty,
               w.name as warehouse_name, w.code as warehouse_code
        FROM warehouse_stock ws
        JOIN warehouses w ON ws.warehouse_id = w.id
        WHERE ws.quantity > 0
        ORDER BY ws.quantity DESC;
    """, fetch_all=True) or []

    ws_map, ws_details_map = {}, {}
    for w_entry in ws_all:
        inv_k = w_entry['inventory_id']
        qty_val = to_dec(w_entry['quantity'])
        ws_map.setdefault(inv_k, {})[w_entry['warehouse_id']] = float(qty_val)
        ws_details_map.setdefault(inv_k, []).append({
            'warehouse_id': w_entry['warehouse_id'], 'warehouse_code': w_entry['warehouse_code'],
            'warehouse_name': w_entry['warehouse_name'], 'name': w_entry['warehouse_name'],
            'quantity': float(qty_val), 'available_qty': float(to_dec(w_entry['available_qty'])),
        })

    for r in rows:
        if r.get('created_at'): r['created_at'] = str(r['created_at'])
        if r.get('updated_at'): r['updated_at'] = str(r['updated_at'])
        r['warehouse_stocks'] = ws_map.get(r['id'], {})
        details = ws_details_map.get(r['id'], [])
        r['warehouse_details'] = details
        if details:
            primary_wh = details[0]
            if not r.get('location'):
                r['location'] = primary_wh['warehouse_name']
            r['warehouse_id'] = primary_wh['warehouse_id']
            r['warehouse_name'] = primary_wh['warehouse_name']
        else:
            r['warehouse_id'] = r.get('warehouse_id') or ''
            r['warehouse_name'] = r.get('location') or ''
        q_dec, c_dec = to_dec(r.get('quantity')), to_dec(r.get('unit_cost'))
        r['quantity'] = r['qty'] = r['current_balance'] = float(q_dec)
        r['unit_cost'] = r['avg_cost'] = float(c_dec)
        r['total_value'] = float(to_dec(q_dec * c_dec))
        u_norm = normalize_uom(r.get('unit') or 'متر')
        r['quantity_meters'] = float(to_dec(convert_uom(float(q_dec), u_norm, 'متر'))) if u_norm in ('متر', 'وار', 'إنش', 'سم', 'رول') else 0.0

    from .pg_ready_queries import attach_variants_to_inventory
    return attach_variants_to_inventory(rows)


def add_or_update_inventory(payload):
    """إضافة أو تحديث بطاقة مادة في المخزون دون الكتابة على الأعمدة المولّدة (total_value)"""
    data = payload.get('data') or payload
    inv_id = clean_str(data.get('id') or data.get('item_id'))
    item_code = clean_str(data.get('item_code') or data.get('code'))
    name = clean_str(data.get('name') or data.get('item_name') or 'خامة قماش')
    m_type = clean_str(data.get('type') or 'Fabric')
    cat = clean_str(data.get('category') or 'أقمشة فاخرة')
    unit = clean_str(data.get('unit') or 'متر')
    qty_dec = to_dec(data.get('quantity') or data.get('qty') or data.get('current_balance') or 0)
    res_dec = to_dec(data.get('reserved_qty') or 0)
    min_dec = to_dec(data.get('min_limit') or data.get('reorder_level') or 5)
    u_cost_in = to_dec(data.get('unit_cost') or data.get('cost') or data.get('cost_per_meter') or data.get('avg_cost') or 0)
    location = clean_str(data.get('location') or '')
    supplier_id = clean_str(data.get('supplier_id') or data.get('supplier') or '') or None
    curr_raw = clean_str(data.get('currency') or '')

    with get_db_cursor(commit=True) as cur:
        base_curr = resolve_base_currency(cur)
        curr = normalize_currency_code(curr_raw) if curr_raw else base_curr
        rate_dec = to_dec(resolve_exchange_rate(cur, curr, data.get('exchange_rate') or 1))
        unit_cost_base = to_dec(u_cost_in * rate_dec)

        if not inv_id:
            cur.execute("SELECT id, item_code FROM inventory WHERE name = %s OR (item_code IS NOT NULL AND item_code = %s) LIMIT 1;", (name, item_code or name))
            ex_row = cur.fetchone()
            if ex_row:
                inv_id = ex_row['id']
                if not item_code: item_code = ex_row['item_code']
        if not inv_id: inv_id = generate_id("MAT")
        if not item_code: item_code = inv_id

        query = """
            INSERT INTO inventory (
                id, item_code, name, type, category, unit, quantity, reserved_qty,
                min_limit, unit_cost, currency, supplier_id, location, status, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Available', CURRENT_TIMESTAMP)
            ON CONFLICT (id) DO UPDATE SET
                item_code = EXCLUDED.item_code, name = EXCLUDED.name, type = EXCLUDED.type, category = EXCLUDED.category,
                unit = EXCLUDED.unit, quantity = EXCLUDED.quantity, reserved_qty = EXCLUDED.reserved_qty,
                min_limit = EXCLUDED.min_limit, unit_cost = EXCLUDED.unit_cost, currency = EXCLUDED.currency,
                supplier_id = COALESCE(EXCLUDED.supplier_id, inventory.supplier_id),
                location = EXCLUDED.location, updated_at = CURRENT_TIMESTAMP
            RETURNING *, name as item_name, quantity as qty, quantity as current_balance, unit_cost as avg_cost, unit_cost as cost;
        """
        cur.execute(query, (inv_id, item_code, name, m_type, cat, unit, qty_dec, res_dec, min_dec, unit_cost_base, base_curr, supplier_id, location))
        res = dict(cur.fetchone())

        from .pg_warehouses import normalize_warehouse_id
        target_wh = normalize_warehouse_id(location, default="")
        if target_wh:
            cur.execute("""
                INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
                VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id, warehouse_id, inventory_id) DO UPDATE SET
                    quantity = EXCLUDED.quantity, reserved_qty = EXCLUDED.reserved_qty, updated_at = CURRENT_TIMESTAMP;
            """, (f"WS-{inv_id}-{target_wh}", target_wh, inv_id, qty_dec, res_dec))

        if res.get('created_at'): res['created_at'] = str(res['created_at'])
        if res.get('updated_at'): res['updated_at'] = str(res['updated_at'])
        res['success'] = True
        return res


def update_inventory_qty(payload):
    """تعديل كمية المخزون المباشرة وحفظ حركة المستودع بدقة Decimal مع مزامنة warehouse_stock"""
    data = payload.get('data') or payload
    item_id = clean_str(data.get('id') or data.get('item_id') or data.get('item_code') or data.get('item_name') or data.get('name'))
    qty_deduct = to_dec(data.get('qty_to_deduct') or 0)
    change = -abs(qty_deduct) if qty_deduct > DEC_0 else to_dec(data.get('change_qty') or data.get('quantity') or data.get('qty') or 0)
    if change == DEC_0:
        raise ValueError("كمية الحركة المخزنية لا يمكن أن تكون صفراً")

    tx_date = clean_str(data.get('date') or data.get('entry_date')) or today_str()
    tx_type = clean_str(data.get('type') or ('PRODUCTION_OUT' if change < DEC_0 else 'ADJUSTMENT'))
    notes = clean_str(data.get('notes') or ('صرف خامات لمعمل التفصيل' if change < DEC_0 else 'تعديل مخزني'))
    wh_raw = clean_str(data.get('warehouse_id') or data.get('warehouse') or '')

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, tx_date)
        cur.execute("SELECT * FROM inventory WHERE id = %s OR item_code = %s OR name = %s LIMIT 1 FOR UPDATE;", (item_id, item_id, item_id))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"لم يتم العثور على الصنف المخزني: {item_id}")

        old_q, u_cost = to_dec(row['quantity']), to_dec(row['unit_cost'])
        new_q = to_dec(old_q + change)
        if new_q < DEC_0:
            raise ValueError(f"الرصيد غير كافٍ للصرف: المتوفر ({old_q}) أقل من المطلوب ({abs(change)})")

        from .pg_warehouses import normalize_warehouse_id
        target_wh = normalize_warehouse_id(wh_raw, default="") if wh_raw else ""
        if not target_wh:
            cur.execute("SELECT warehouse_id FROM warehouse_stock WHERE inventory_id = %s ORDER BY quantity DESC LIMIT 1;", (row['id'],))
            ws_f = cur.fetchone()
            target_wh = ws_f['warehouse_id'] if ws_f else normalize_warehouse_id("", default=None)

        cur.execute("UPDATE inventory SET quantity = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *, name as item_name, quantity as current_balance, quantity as qty;", (new_q, row['id']))
        updated_row = dict(cur.fetchone())

        if target_wh:
            cur.execute("""
                INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
                VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id, warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + %s, updated_at = CURRENT_TIMESTAMP;
            """, (f"WS-{row['id']}-{target_wh}", target_wh, row['id'], max(DEC_0, change), change))

        cur.execute("""
            INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, notes)
            VALUES (%s, %s, %s, %s, %s, %s, 'MANUAL', %s);
        """, (generate_id("ITXN"), row['id'], target_wh or None, tx_type, change, u_cost, notes))

        updated_row['new_qty'] = new_q
        updated_row['new_total'] = to_dec(new_q * u_cost)
        updated_row['success'] = True
        return updated_row


from .pg_inventory_delete import delete_inventory  # noqa: F401
