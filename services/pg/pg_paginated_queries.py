# services/pg/pg_paginated_queries.py
# Server-Side Paginated & pg_trgm Search Queries for 5 High-Growth Domains (<= 220 lines)

from decimal import Decimal
from psycopg2 import sql
from db_client import get_db_cursor
from services.pg.pg_pagination import execute_paginated_sql, is_pagination_requested, parse_pagination_params

DOMAIN_SPECS = {
    'orders': {
        'select': "SELECT o.id, o.order_no, o.customer_id, o.product_id, o.variant_id, o.quantity, o.order_date, o.delivery_date, o.currency, o.subtotal, o.discount, o.tax, o.total_amount, o.paid_amount, o.remaining_amount, o.payment_status, o.production_status, o.payment_method, o.status, o.notes, o.created_at, COALESCE(c.name, 'عميل') AS customer_name, COALESCE(c.phone, '') AS customer_phone",
        'from': 'FROM public.orders o LEFT JOIN public.customers c ON o.customer_id = c.id',
        'base_where': [],
        'sorts': {'created_at': 'o.created_at', 'order_date': 'o.order_date', 'delivery_date': 'o.delivery_date', 'total_amount': 'o.total_amount', 'order_no': 'o.order_no'},
        'default_sort': 'created_at', 'default_dir': 'DESC',
        'search_cols': ['o.order_no', 'c.name', 'c.phone', 'o.notes'],
        'date_col': 'o.order_date',
        'status_sql': '(o.status = %s OR o.production_status = %s)', 'status_arity': 2,
    },
    'purchases': {
        'select': "SELECT p.id, p.invoice_no, p.supplier_id, p.supplier_name, p.supplier_phone, p.invoice_date, p.item_name, p.unit, p.quantity, p.unit_price, p.currency, p.grand_total_yer, p.receipt_status, p.payment_status, p.notes, p.created_at, w.name AS warehouse_name",
        'from': 'FROM public.purchases p LEFT JOIN public.warehouses w ON p.warehouse_id = w.id',
        'base_where': ["(p.receipt_status IS NULL OR p.receipt_status != 'Cancelled')"],
        'sorts': {'invoice_date': 'p.invoice_date', 'created_at': 'p.created_at', 'grand_total_yer': 'p.grand_total_yer', 'invoice_no': 'p.invoice_no'},
        'default_sort': 'invoice_date', 'default_dir': 'DESC',
        'search_cols': ['p.invoice_no', 'p.supplier_name', 'p.item_name', 'p.notes'],
        'date_col': 'p.invoice_date',
        'status_sql': '(p.receipt_status = %s OR p.payment_status = %s)', 'status_arity': 2,
    },
    'inventory': {
        'select': "SELECT i.id, i.item_code, i.name, i.name AS item_name, i.type, i.category, i.unit, COALESCE(i.item_type, 'raw_material') AS item_type, i.quantity, i.quantity AS quantity_meters, i.quantity AS current_balance, COALESCE(i.reserved_qty, 0) AS reserved_qty, COALESCE(i.min_limit, 5.0) AS min_limit, COALESCE(i.unit_cost, 0.0) AS unit_cost, COALESCE(i.selling_price, 0.0) AS selling_price, COALESCE(i.quantity, 0.0) * COALESCE(i.unit_cost, 0.0) AS total_value, i.currency, COALESCE(s.name, 'مورد عام') AS supplier, i.location, COALESCE(i.status, 'Available') AS status, i.created_at",
        'from': 'FROM public.inventory i LEFT JOIN public.suppliers s ON i.supplier_id = s.id',
        'base_where': [],
        'sorts': {'name': 'i.name', 'quantity': 'i.quantity', 'unit_cost': 'i.unit_cost', 'created_at': 'i.created_at', 'item_code': 'i.item_code'},
        'default_sort': 'name', 'default_dir': 'ASC',
        'search_cols': ['i.name', 'i.item_code', 'i.category', 'i.style_code'],
        'date_col': 'i.created_at',
        'status_sql': 'i.status = %s', 'status_arity': 1,
    },
    'journal_entries': {
        'select': "SELECT j.id, j.entry_no, j.entry_date, j.description, j.debit_account_id, j.credit_account_id, j.amount, j.total_amount, j.base_amount, j.ref_type, j.ref_id, j.currency, j.exchange_rate, j.status, j.notes, j.created_by, j.created_at",
        'from': 'FROM public.journal_entries j',
        'base_where': [],
        'sorts': {'created_at': 'j.created_at', 'entry_date': 'j.entry_date', 'entry_no': 'j.entry_no', 'total_amount': 'j.total_amount'},
        'default_sort': 'created_at', 'default_dir': 'DESC',
        'search_cols': ['j.entry_no', 'j.description', 'j.ref_id', 'j.notes'],
        'date_col': 'j.entry_date',
        'status_sql': 'j.status = %s', 'status_arity': 1,
    },
    'customers': {
        'select': "SELECT c.id, c.id AS customer_id, c.name, c.name AS customer_name, c.phone, c.phone_alt, c.platform, c.handle, c.category, c.city, c.street, c.children_count, c.current_balance, c.total_amount, c.deposit_amount, c.paid_amount, c.remaining_amount, c.status, c.notes, c.created_at, c.updated_at",
        'from': 'FROM public.customers c',
        'base_where': ["c.id != 'CUST-GENERAL'"],
        'sorts': {'created_at': 'c.created_at', 'name': 'c.name', 'current_balance': 'c.current_balance', 'total_amount': 'c.total_amount'},
        'default_sort': 'created_at', 'default_dir': 'DESC',
        'search_cols': ['c.name', 'c.phone', 'c.city', 'c.notes'],
        'date_col': 'c.created_at',
        'status_sql': 'c.status = %s', 'status_arity': 1,
    },
}


def _stringify_dates(rows: list) -> list:
    for r in rows:
        for k in ('created_at', 'updated_at', 'order_date', 'delivery_date', 'invoice_date', 'entry_date'):
            if r.get(k) is not None:
                r[k] = str(r[k])
    return rows


def query_paginated_domain(domain: str, params: dict | None = None, *, tenant_id: str = None, cur=None) -> tuple[list, dict]:
    spec = DOMAIN_SPECS.get(domain)
    if not spec:
        raise ValueError(f'Unsupported paginated domain: {domain!r}')
    parsed = parse_pagination_params(params, allowed_sorts=spec['sorts'], default_sort=spec['default_sort'], default_dir=spec['default_dir'])
    where_clauses = [sql.SQL(w) for w in spec['base_where']]
    sql_params = []
    if parsed['search']:
        like_val = f"%{parsed['search']}%"
        or_parts = [sql.SQL('COALESCE(') + sql.SQL(col) + sql.SQL(", '') ILIKE %s") for col in spec['search_cols']]
        where_clauses.append(sql.SQL('(') + sql.SQL(' OR ').join(or_parts) + sql.SQL(')'))
        sql_params.extend([like_val] * len(spec['search_cols']))
    if parsed['status'] and parsed['status'] not in ('الكل', 'ALL', 'all'):
        where_clauses.append(sql.SQL(spec['status_sql']))
        sql_params.extend([parsed['status']] * spec['status_arity'])
    if parsed['date_from']:
        where_clauses.append(sql.SQL(spec['date_col']) + sql.SQL('::date >= %s::date'))
        sql_params.append(parsed['date_from'])
    if parsed['date_to']:
        where_clauses.append(sql.SQL(spec['date_col']) + sql.SQL('::date <= %s::date'))
        sql_params.append(parsed['date_to'])

    def _run(c):
        rows, meta = execute_paginated_sql(
            c, select_sql=spec['select'], from_sql=spec['from'],
            where_clauses=where_clauses, sql_params=sql_params,
            sort_expr=parsed['sort_expr'], sort_dir=parsed['sort_dir'],
            page=parsed['page'], page_size=parsed['page_size'],
        )
        return _stringify_dates(rows), meta

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False, tenant_id=tenant_id) as local_cur:
        return _run(local_cur)


def try_paginated_response(domain: str, args: dict | None) -> tuple[dict, int] | None:
    """Backward-compatible route adapter: returns None when legacy non-paginated response is expected."""
    if not is_pagination_requested(args):
        return None
    try:
        rows, meta = query_paginated_domain(domain, args)
    except ValueError as exc:
        return {'success': False, 'error': str(exc)}, 400
    payload = {'success': True, 'data': rows, 'count': len(rows), 'pagination': meta}
    if domain == 'customers':
        payload['customers'] = rows
    elif domain == 'inventory':
        tot_val = sum((Decimal(str(r.get('total_value') or 0)) for r in rows), Decimal('0'))
        tot_m = sum((Decimal(str(r.get('quantity_meters') or 0)) for r in rows), Decimal('0'))
        payload['summary'] = {'total_inventory_value': tot_val.quantize(Decimal('0.0001')), 'total_fabrics_meters': tot_m.quantize(Decimal('0.0001'))}
    return payload, 200
