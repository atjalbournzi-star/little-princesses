# services/pg/pg_pos_pricing.py
# Zero-Trust Backend POS Pricing, Batch Variant Price Verification & Discount Guard
# Architectural Standards: Strictly < 220 lines per file

from decimal import Decimal, ROUND_HALF_UP
from .db_pool import clean_str
from .pg_vat import apply_vat_to_lines
from .decimal_math import to_dec as _d

DEC_4 = Decimal('0.0001')


_PRICE_SOURCE_SQL = {
    ("public.product_variants", "selling_price"): "SELECT id, selling_price AS price FROM public.product_variants WHERE id = ANY(%s);",
    ("public.inventory", "selling_price"): "SELECT id, selling_price AS price FROM public.inventory WHERE id = ANY(%s);",
    ("public.products", "base_price"): "SELECT id, base_price AS price FROM public.products WHERE id = ANY(%s);",
}


def _batch_positive_prices(cur, table_sql, col_sql, ids):
    if not ids:
        return {}
    query = _PRICE_SOURCE_SQL.get((table_sql, col_sql))
    if not query:
        raise ValueError(f"Unsupported price source: {table_sql}.{col_sql}")
    cur.execute(query, (list(ids),))
    found = {}
    for row in (cur.fetchall() or []):
        val = row.get('price')
        if val is not None:
            dec_val = _d(val)
            if dec_val > 0:
                found[row['id']] = dec_val
    return found


def resolve_pos_pricing(cur, items, data):
    """
    Validates POS line quantities, batch-resolves authoritative selling prices from DB
    (product_variants.selling_price -> inventory.selling_price -> products.base_price -> fallback),
    and computes subtotal, discount, gift_wrap_fee, and total_amount server-side.
    """
    raw_disc = _d(data.get('discount') or 0)
    if raw_disc < 0:
        raise ValueError("قيمة الخصم لا يمكن أن تكون سالبة")
    gift_wrap = bool(data.get('gift_wrap', False))
    raw_gift = _d(data.get('gift_wrap_fee') or 0) if gift_wrap else Decimal('0.0000')
    if raw_gift < 0:
        raise ValueError("رسوم التغليف لا يمكن أن تكون سالبة")

    raw_items = list(items or [])
    var_ids = {clean_str(i.get('variant_id')) for i in raw_items if clean_str(i.get('variant_id'))}
    var_prices = _batch_positive_prices(cur, "public.product_variants", "selling_price", var_ids)

    missing_pids = {
        clean_str(i.get('product_id') or i.get('inventory_id') or i.get('id'))
        for i in raw_items
        if clean_str(i.get('variant_id')) not in var_prices
        and clean_str(i.get('product_id') or i.get('inventory_id') or i.get('id'))
    }
    inv_prices = _batch_positive_prices(cur, "public.inventory", "selling_price", missing_pids)
    still_missing = missing_pids - set(inv_prices.keys())
    prod_prices = _batch_positive_prices(cur, "public.products", "base_price", still_missing)

    priced_items = []
    subtotal = Decimal('0.0000')

    for itm in raw_items:
        qty = _d(itm.get('quantity') or itm.get('qty') or 1)
        if qty <= 0:
            raise ValueError("كمية الصنف يجب أن تكون أكبر من الصفر")

        var_id = clean_str(itm.get('variant_id')) or None
        p_id = clean_str(itm.get('product_id') or itm.get('inventory_id') or itm.get('id'))
        db_price = var_prices.get(var_id) if var_id else None
        if db_price is None and p_id:
            db_price = inv_prices.get(p_id)
        if db_price is None and p_id:
            db_price = prod_prices.get(p_id)

        client_price = _d(itm.get('unit_price') if itm.get('unit_price') is not None else itm.get('price', 0))
        u_price = db_price if db_price is not None else client_price
        if u_price < 0:
            raise ValueError("سعر الصنف لا يمكن أن يكون قيمة سالبة")

        t_price = (qty * u_price).quantize(DEC_4, rounding=ROUND_HALF_UP)
        subtotal += t_price
        enriched = dict(itm)
        enriched['_qty'] = qty
        enriched['_unit_price'] = u_price
        enriched['_total_price'] = t_price
        priced_items.append(enriched)

    if raw_disc > subtotal:
        raise ValueError("قيمة الخصم لا يمكن أن تتجاوز إجمالي الفاتورة")

    tax_amt = apply_vat_to_lines(priced_items, raw_disc, price_key='_total_price', out_prefix='_')
    tot_amt = max(Decimal('0.0000'), (subtotal - raw_disc + raw_gift + tax_amt).quantize(DEC_4, rounding=ROUND_HALF_UP))
    return priced_items, subtotal, raw_disc, gift_wrap, raw_gift, tot_amt
