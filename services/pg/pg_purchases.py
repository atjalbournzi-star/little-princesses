# services/pg/pg_purchases.py
# Purchases queries, line item joins, and facade re-exports for purchasing workflows

from .db_pool import execute_query
from .pg_purchases_write import add_purchase, update_purchase
from .pg_purchases_cancel import cancel_purchase, delete_purchase, reconcile_inventory_governance, purge_purchases
from .pg_purchase_return import return_purchase_items


def _format_purchase_row(r, pur_items):
    """تنسيق صف فاتورة المشتريات وتوحيد الوحدات"""
    if r.get('created_at'): r['created_at'] = str(r['created_at'])
    if r.get('invoice_date'): r['invoice_date'] = str(r['invoice_date'])
    r['bill_no'] = r.get('invoice_no') or r.get('id') or ''
    r['purchase_no'] = r['bill_no']
    r['supplier'] = r.get('supplier_name') or 'مورد عام'
    r['item'] = r['fabric_name'] = r.get('item_name') or ''
    r['qty'] = float(r.get('quantity') or 0.0)
    r['price'] = r['cost_per_unit'] = float(r.get('unit_price') or 0.0)
    r['total'] = float(r.get('original_amount') or (r['qty'] * r['price']))
    r['pay_type'] = r.get('payment_method') or 'نقدي'
    r['payment_source'] = r.get('payment_account_code') or '101 - الصندوق الرئيسي'
    r['transfer_no'] = r.get('transaction_ref') or ''
    r['date'] = str(r.get('invoice_date') or (r.get('created_at', '')[:10] if r.get('created_at') else ''))
    r['receipt_url'] = r['image_path'] = r.get('receipt_attachment') or r.get('receipt_url') or ''
    r['invoice_image_url'] = r.get('invoice_attachment') or r.get('invoice_image_url') or r.get('invoice_url') or ''
    r['items'] = pur_items
    r['warehouse_id'] = r.get('warehouse_id') or ''
    r['warehouse_name'] = r.get('warehouse_name') or ''
    rate = float(r.get('exchange_rate') or 1.0)
    grand_yer = float(r.get('grand_total_yer') or 0.0)
    orig_raw = float(r.get('original_amount') or r['total'] or 0.0)
    disc, ship, fees = float(r.get('discount') or 0.0), float(r.get('shipping_cost') or 0.0), float(r.get('transfer_fee') or 0.0)
    net_orig = round(grand_yer / rate, 4) if (rate > 0 and grand_yer > 0) else round(max(0.0, orig_raw - disc + ship + fees), 4)
    r['net_original_amount'] = r['net_amount'] = net_orig
    from .uom_service import normalize_uom, convert_uom
    if pur_items and len(pur_items) > 1:
        u_set = list({normalize_uom(it.get('unit')) for it in pur_items if it.get('unit')})
        if len(u_set) > 1:
            len_u = ('متر', 'وار', 'سم', 'إنش', 'رول')
            if all(u in len_u for u in u_set):
                r['unified_quantity'] = round(sum(convert_uom(it.get('qty', 0), it.get('unit'), 'متر') for it in pur_items), 2)
                r['unified_unit'], r['is_multi_unit'] = 'متر', True
                r['multi_unit_label'] = f"{r['unified_quantity']} متر (موحد)"
            else:
                r['unified_quantity'], r['unified_unit'], r['is_multi_unit'] = len(pur_items), 'أصناف (مشكل)', True
                r['multi_unit_label'] = f"{len(pur_items)} أصناف (مشكل)"
        else:
            r['unified_quantity'] = sum(float(it.get('qty', 0)) for it in pur_items)
            r['unified_unit'], r['is_multi_unit'] = (u_set[0] if u_set else (r.get('unit') or 'متر')), False
            r['multi_unit_label'] = f"{r['unified_quantity']} {r['unified_unit']}"
    elif r.get('unit') == 'مشكل':
        r['unified_quantity'], r['unified_unit'], r['is_multi_unit'] = (r['qty'] or 1), 'أصناف (مشكل)', True
        r['multi_unit_label'] = f"{int(r['unified_quantity'])} أصناف (مشكل)" if r['qty'] > 0 else "أصناف متعددة (مشكل)"
    else:
        r['unified_quantity'], r['unified_unit'], r['is_multi_unit'] = r['qty'], (r.get('unit') or 'متر'), False
        r['multi_unit_label'] = f"{r['qty']} {r['unified_unit']}"
    return r


def get_purchases(params=None):
    """استرجاع فواتير المشتريات وبنودها التفصيلية في جولة استعلام واحدة"""
    params = params or {}
    include_cancelled = params.get('include_cancelled', False)
    where_clause = "" if include_cancelled else "WHERE (p.receipt_status IS NULL OR p.receipt_status != 'Cancelled')"
    query = f"""
        WITH default_wh AS (
            SELECT id FROM warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1
        ),
        pur AS (
            SELECT p.id, p.invoice_no, p.supplier_id, p.supplier_name, p.supplier_phone, p.invoice_date,
                   p.item_name, p.unit, p.quantity, p.unit_price, p.currency, p.exchange_rate,
                   p.original_amount, p.discount, p.amount_yer, p.shipping_cost, p.transfer_fee, p.grand_total_yer,
                   p.payment_method, p.payment_account_code, p.transaction_ref,
                   CASE WHEN p.invoice_attachment LIKE 'data:%%' OR LENGTH(COALESCE(p.invoice_attachment, '')) > 500 THEN '' ELSE p.invoice_attachment END AS invoice_attachment,
                   CASE WHEN p.receipt_attachment LIKE 'data:%%' OR LENGTH(COALESCE(p.receipt_attachment, '')) > 500 THEN '' ELSE p.receipt_attachment END AS receipt_attachment,
                   (LENGTH(COALESCE(p.invoice_attachment, '')) > 500 OR p.invoice_attachment LIKE 'data:%%') AS has_invoice_attachment,
                   (LENGTH(COALESCE(p.receipt_attachment, '')) > 500 OR p.receipt_attachment LIKE 'data:%%') AS has_receipt_attachment,
                   p.receipt_status, p.payment_status, p.notes, p.created_at, p.created_by,
                   COALESCE(
                       p.warehouse_id,
                       (SELECT it.warehouse_id FROM inventory_transactions it WHERE it.reference_id = p.id AND it.reference_type = 'purchases' AND it.warehouse_id IS NOT NULL LIMIT 1),
                       (SELECT sm.warehouse_id FROM stock_movements sm WHERE sm.reference_id = p.id AND sm.reference_type = 'purchases' AND sm.warehouse_id IS NOT NULL LIMIT 1),
                       (SELECT id FROM default_wh)
                   ) AS warehouse_id,
                   w.name AS warehouse_name
            FROM purchases p
            LEFT JOIN warehouses w ON (p.warehouse_id = w.id)
            {where_clause}
            ORDER BY p.invoice_date DESC, p.created_at DESC
        ),
        items_agg AS (
            SELECT pi.purchase_id,
                   json_agg(
                       json_build_object(
                           'id', pi.id, 'item_name', pi.item_name, 'unit', pi.unit,
                           'qty', COALESCE(pi.quantity, 0.0), 'cost', COALESCE(pi.unit_price, 0.0),
                           'total', COALESCE(pi.total_price, 0.0), 'notes', pi.notes
                       ) ORDER BY pi.id ASC
                   ) AS items
            FROM purchase_items pi
            WHERE pi.purchase_id IN (SELECT id FROM pur)
            GROUP BY pi.purchase_id
        )
        SELECT pur.*, COALESCE(items_agg.items, '[]'::json) AS agg_items
        FROM pur
        LEFT JOIN items_agg ON items_agg.purchase_id = pur.id
        ORDER BY pur.invoice_date DESC, pur.created_at DESC;
    """
    rows = execute_query(query, fetch_all=True) or []
    out = []
    for r in rows:
        items = [
            {
                "id": it.get('id'), "item_name": it.get('item_name'), "unit": it.get('unit'),
                "qty": float(it.get('qty') or 0.0), "cost": float(it.get('cost') or 0.0),
                "total": float(it.get('total') or 0.0), "notes": it.get('notes'),
            }
            for it in (r.pop('agg_items', None) or [])
        ]
        out.append(_format_purchase_row(r, items))
    return out


def get_purchase_by_id(purchase_id):
    """استرجاع فاتورة مشتريات محددة مع بنودها في جولة استعلام واحدة"""
    if not purchase_id: return None
    pid_str = str(purchase_id).strip()
    query = """
        WITH default_wh AS (
            SELECT id FROM warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1
        ),
        pur AS (
            SELECT p.*,
                   COALESCE(
                       p.warehouse_id,
                       (SELECT it.warehouse_id FROM inventory_transactions it WHERE it.reference_id = p.id AND it.reference_type = 'purchases' AND it.warehouse_id IS NOT NULL LIMIT 1),
                       (SELECT sm.warehouse_id FROM stock_movements sm WHERE sm.reference_id = p.id AND sm.reference_type = 'purchases' AND sm.warehouse_id IS NOT NULL LIMIT 1),
                       (SELECT id FROM default_wh)
                   ) AS warehouse_id,
                   w.name AS warehouse_name
            FROM purchases p
            LEFT JOIN warehouses w ON (p.warehouse_id = w.id)
            WHERE p.id = %s OR p.invoice_no = %s
            LIMIT 1
        )
        SELECT pur.*,
               COALESCE((
                   SELECT json_agg(
                       json_build_object(
                           'id', pi.id, 'item_name', pi.item_name, 'unit', pi.unit,
                           'qty', COALESCE(pi.quantity, 0.0), 'cost', COALESCE(pi.unit_price, 0.0),
                           'total', COALESCE(pi.total_price, 0.0), 'notes', pi.notes
                       ) ORDER BY pi.id ASC
                   )
                   FROM purchase_items pi WHERE pi.purchase_id = pur.id
               ), '[]'::json) AS agg_items
        FROM pur;
    """
    row = execute_query(query, params=(pid_str, pid_str), fetch_one=True)
    if not row: return None
    pur_items = [
        {
            "id": it.get('id'), "item_name": it.get('item_name'), "unit": it.get('unit'),
            "qty": float(it.get('qty') or 0.0), "cost": float(it.get('cost') or 0.0),
            "total": float(it.get('total') or 0.0), "notes": it.get('notes'),
        }
        for it in (row.pop('agg_items', None) or [])
    ]
    return _format_purchase_row(row, pur_items)
