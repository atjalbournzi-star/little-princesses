# services/pg/pg_pagination.py
# Unified Server-Side Pagination, Whitelisted Sorting & pg_trgm Search Helper (<= 120 lines)

import math
import re
from psycopg2 import sql

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25
_ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_TRIGGERS = ('page', 'page_size', 'per_page', 'paginated', 'sort_by', 'sort_dir', 'search', 'q', 'date_from', 'date_to')


def is_pagination_requested(params: dict | None) -> bool:
    return isinstance(params, dict) and any(str(params.get(k) or '').strip() != '' for k in _TRIGGERS)


def _int_bound(raw, default: int, lo: int, hi: int) -> int:
    if raw in (None, ''):
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f'Invalid integer pagination parameter: {raw!r}') from exc


def _iso_date(raw, field_name: str) -> str | None:
    val = str(raw or '').strip()
    if not val:
        return None
    if not _ISO_DATE_RE.match(val):
        raise ValueError(f'Invalid {field_name} format; expected YYYY-MM-DD')
    return val


def parse_pagination_params(
    params: dict | None, *, allowed_sorts: dict[str, str], default_sort: str,
    default_dir: str = 'DESC', default_page_size: int = DEFAULT_PAGE_SIZE, max_page_size: int = MAX_PAGE_SIZE,
) -> dict:
    p = params or {}
    page = _int_bound(p.get('page'), 1, 1, 100000)
    raw_ps = p.get('page_size') if p.get('page_size') not in (None, '') else p.get('per_page')
    page_size = _int_bound(raw_ps, default_page_size, 1, max_page_size)
    raw_sort = str(p.get('sort_by') or '').strip().lower()
    if raw_sort:
        if raw_sort not in allowed_sorts:
            raise ValueError(f'Invalid sort_by field: {raw_sort!r}')
        sort_key = raw_sort
    else:
        sort_key = default_sort
    raw_dir = str(p.get('sort_dir') or '').strip().upper()
    if raw_dir:
        if raw_dir not in ('ASC', 'DESC'):
            raise ValueError(f'Invalid sort_dir value: {raw_dir!r}')
        sort_dir = raw_dir
    else:
        sort_dir = 'ASC' if str(default_dir).upper() == 'ASC' else 'DESC'
    search = str(p.get('search') if p.get('search') not in (None, '') else (p.get('q') or '')).strip()[:120]
    return {
        'page': page, 'page_size': page_size, 'offset': (page - 1) * page_size,
        'sort_key': sort_key, 'sort_expr': allowed_sorts[sort_key], 'sort_dir': sort_dir,
        'search': search, 'status': str(p.get('status') or '').strip()[:64],
        'date_from': _iso_date(p.get('date_from'), 'date_from'),
        'date_to': _iso_date(p.get('date_to'), 'date_to'),
    }


def build_pagination_meta(total: int, page: int, page_size: int) -> dict:
    safe_total = max(0, int(total))
    total_pages = max(1, math.ceil(safe_total / page_size)) if safe_total > 0 else 1
    return {
        'page': page, 'page_size': page_size, 'total': safe_total,
        'total_pages': total_pages, 'has_next': page < total_pages, 'has_prev': page > 1,
    }


def execute_paginated_sql(
    cur, *, select_sql: str, from_sql: str, where_clauses: list, sql_params: list,
    sort_expr: str, sort_dir: str, page: int, page_size: int,
) -> tuple[list, dict]:
    where_sql = (sql.SQL(' WHERE ') + sql.SQL(' AND ').join(where_clauses)) if where_clauses else sql.SQL('')
    cur.execute(sql.SQL('SELECT COUNT(*) AS total ') + sql.SQL(from_sql) + where_sql, list(sql_params))
    total = int((cur.fetchone() or {}).get('total') or 0)
    dir_sql = sql.SQL(' ASC') if sort_dir == 'ASC' else sql.SQL(' DESC')
    data_q = (
        sql.SQL(select_sql) + sql.SQL(' ') + sql.SQL(from_sql) + where_sql
        + sql.SQL(' ORDER BY ') + sql.SQL(sort_expr) + dir_sql + sql.SQL(' LIMIT %s OFFSET %s')
    )
    cur.execute(data_q, list(sql_params) + [page_size, (page - 1) * page_size])
    rows = [dict(r) for r in (cur.fetchall() or [])]
    return rows, build_pagination_meta(total, page, page_size)
