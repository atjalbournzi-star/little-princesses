# services/pg/pg_customer_stats.py
# Live Executive KPI Aggregations for CRM Customers Ribbon (Zero Hardcode, Decimal Precision)

import json
from decimal import Decimal, ROUND_HALF_UP
from .db_pool import get_db_cursor, clean_str

_CLOSED_STATUSES = (
    'delivered', 'completed', 'cancelled', 'canceled',
    'تم التسليم', 'مكتمل', 'ملغي',
)
_COMPLETED_STATUSES = ('delivered', 'completed', 'تم التسليم', 'مكتمل')
_CANCELLED_STATUSES = ('cancelled', 'canceled', 'ملغي', 'returned', 'مرتجع')


def _to_dec(val):
    if val is None:
        return Decimal('0.0000')
    try:
        return Decimal(str(val)).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal('0.0000')


def _is_in(val, pool):
    s = clean_str(val).lower()
    return any(k in s for k in pool) if s else False


def _extract_categories(db_cats, raw_setting):
    extras = ['جديد', 'دائم', 'VIP']
    if isinstance(raw_setting, str) and raw_setting.strip():
        if raw_setting.strip().startswith('['):
            try:
                parsed = json.loads(raw_setting)
                if isinstance(parsed, list):
                    extras = parsed + extras
            except Exception:
                pass
        else:
            extras = [s.strip() for s in raw_setting.split(',')] + extras
    seen, out = set(), []
    for item in list(db_cats or []) + extras:
        val = clean_str(item)
        if val and val not in seen:
            seen.add(val)
            out.append(val)
    return out


def get_customer_kpi_stats(currency_code=None):
    """استخراج مؤشرات الأداء التنفيذية الحية للعملاء في جولة استعلام واحدة"""
    req_curr = clean_str(currency_code).upper()

    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT code, symbol, exchange_rate, is_base FROM currencies ORDER BY is_base DESC, code ASC
                ) t), '[]'::json) AS currencies,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT id, category, current_balance, total_amount, paid_amount, deposit_amount, remaining_amount
                    FROM customers
                    WHERE id != 'CUST-GENERAL' AND COALESCE(LOWER(status), 'active') NOT IN ('deleted', 'archived')
                ) t), '[]'::json) AS customers,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT id, customer_id, status, production_status, currency, exchange_rate,
                           subtotal, total_amount, paid_amount, deposit_amount, remaining_amount,
                           delivery_fee, delivery_payment_mode
                    FROM orders
                ) t), '[]'::json) AS orders,
                COALESCE((SELECT current_balance FROM chart_of_accounts WHERE id = 'ACC-104' OR account_code = '104' LIMIT 1), 0) AS ar_gl_bal,
                (SELECT value FROM system_settings WHERE key = 'crm_categories' LIMIT 1) AS crm_cats_raw;
        """)
        payload = cur.fetchone() or {}

    currencies = list(payload.get('currencies') or [])
    customers = list(payload.get('customers') or [])
    orders = list(payload.get('orders') or [])
    ar_gl_base = _to_dec(payload.get('ar_gl_bal'))
    defined_categories = _extract_categories([c.get('category') for c in customers], payload.get('crm_cats_raw'))

    base_curr = next((c for c in currencies if c.get('is_base')), None) or (currencies[0] if currencies else {})
    active_curr = next((c for c in currencies if clean_str(c.get('code')).upper() == req_curr), None) or base_curr
    rate_map = {
        clean_str(c.get('code')).upper(): (_to_dec(c.get('exchange_rate')) or Decimal('1.0000'))
        for c in currencies if c.get('code')
    }
    active_code = clean_str(active_curr.get('code')).upper()
    active_symbol = clean_str(active_curr.get('symbol')) or active_code
    active_rate = _to_dec(active_curr.get('exchange_rate'))
    if active_rate <= Decimal('0'):
        active_rate = Decimal('1.0000')

    total_customers = len(customers)
    cat_counts = {cat: 0 for cat in defined_categories}
    for c in customers:
        cat = clean_str(c.get('category'))
        if cat:
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    categories_breakdown = [
        {
            'category': cat,
            'count': cnt,
            'percentage': int(round((cnt / total_customers) * 100)) if total_customers > 0 else 0,
        }
        for cat, cnt in cat_counts.items()
    ]

    orders_active, orders_completed = 0, 0
    active_order_cids, completed_order_cids = set(), set()
    orders_by_cust = {}

    for o in orders:
        st, pst = o.get('status'), o.get('production_status')
        if _is_in(st, _CANCELLED_STATUSES) or _is_in(pst, _CANCELLED_STATUSES):
            continue
        cid = clean_str(o.get('customer_id'))
        if cid:
            orders_by_cust.setdefault(cid, []).append(o)
        if _is_in(st, _COMPLETED_STATUSES) or _is_in(pst, _COMPLETED_STATUSES):
            orders_completed += 1
            if cid:
                completed_order_cids.add(cid)
        elif not (_is_in(st, _CLOSED_STATUSES) or _is_in(pst, _CLOSED_STATUSES)):
            orders_active += 1
            if cid:
                active_order_cids.add(cid)

    total_remaining_base = Decimal('0.0000')
    due_balance_cids = []

    for c in customers:
        cid = clean_str(c.get('id'))
        c_ords = orders_by_cust.get(cid, [])
        cust_rem_base = Decimal('0.0000')
        db_bal = max(Decimal('0.0000'), _to_dec(c.get('current_balance')))
        if db_bal > Decimal('0.0000'):
            cust_rem_base += db_bal
        elif c_ords:
            for o in c_ords:
                o_curr = clean_str(o.get('currency')).upper()
                o_rate = _to_dec(o.get('exchange_rate'))
                if o_rate <= Decimal('0'):
                    o_rate = rate_map.get(o_curr, Decimal('1.0000'))
                is_pre = clean_str(o.get('delivery_payment_mode')) == 'PREPAID_VIA_ATELIER'
                o_tot, o_sub, o_fee = _to_dec(o.get('total_amount')), _to_dec(o.get('subtotal')), _to_dec(o.get('delivery_fee'))
                if not is_pre and o_fee > Decimal('0') and o_sub > Decimal('0') and o_tot > o_sub:
                    o_tot = o_sub
                o_paid = _to_dec(o.get('paid_amount') if o.get('paid_amount') is not None else o.get('deposit_amount'))
                cust_rem_base += (max(Decimal('0.0000'), o_tot - o_paid) * o_rate)
        else:
            c_tot = _to_dec(c.get('total_amount'))
            c_paid = _to_dec(c.get('paid_amount') if c.get('paid_amount') is not None else c.get('deposit_amount'))
            c_rem = max(Decimal('0.0000'), c_tot - c_paid) if c_tot > Decimal('0') else max(Decimal('0.0000'), _to_dec(c.get('remaining_amount') or c.get('current_balance')))
            cust_rem_base += c_rem

        if cust_rem_base > Decimal('0.0000'):
            total_remaining_base += cust_rem_base
            if cid:
                due_balance_cids.append(cid)

    total_remaining = (total_remaining_base / active_rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    return {
        'total_customers': total_customers, 'categories': categories_breakdown,
        'orders_active': orders_active, 'orders_completed': orders_completed,
        'total_remaining': float(total_remaining),
        'total_remaining_base': float(total_remaining_base.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
        'ar_gl_balance': float(ar_gl_base.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
        'ar_variance': float((total_remaining_base - ar_gl_base).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
        'currency_code': active_code, 'currency_symbol': active_symbol,
        'customers_with_balance': len(due_balance_cids),
        'active_order_customer_ids': sorted(active_order_cids),
        'completed_order_customer_ids': sorted(completed_order_cids),
        'due_balance_customer_ids': due_balance_cids,
    }
