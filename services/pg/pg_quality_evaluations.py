# services/pg/pg_quality_evaluations.py
# Persistent Master Quality Evaluations Repository (Zero Hardcoding, Zero Runtime DDL)

from decimal import Decimal
import logging
from .db_pool import get_db_cursor, clean_num, clean_str, generate_id, today_str

logger = logging.getLogger("LittlePrincesses_PG_QualityEvaluations")

_FK_QUERIES = {
    'products': 'SELECT id FROM products WHERE id = %s LIMIT 1;',
    'orders': 'SELECT id FROM orders WHERE id = %s LIMIT 1;',
    'customers': 'SELECT id FROM customers WHERE id = %s LIMIT 1;',
    'employees': 'SELECT id FROM employees WHERE id = %s LIMIT 1;',
    'suppliers': 'SELECT id FROM suppliers WHERE id = %s LIMIT 1;',
}

_SQL_UPSERT_EVAL = (
    "INSERT INTO public.quality_evaluations ("
    "id, record_date, evaluation_type, entity_type, entity_id, entity_name, "
    "department, related_product_id, related_order_id, related_customer_id, "
    "related_employee_id, related_supplier_id, related_material_id, "
    "quality_criteria, metric_code, score, max_score, percentage, "
    "status, severity, comment, root_cause, corrective_action, responsible_id, cost"
    ") VALUES ("
    "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
    "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s"
    ") ON CONFLICT (id) DO UPDATE SET "
    "evaluation_type = EXCLUDED.evaluation_type, "
    "entity_type = EXCLUDED.entity_type, "
    "entity_name = EXCLUDED.entity_name, "
    "score = EXCLUDED.score, "
    "max_score = EXCLUDED.max_score, "
    "percentage = EXCLUDED.percentage, "
    "status = EXCLUDED.status, "
    "severity = EXCLUDED.severity, "
    "comment = EXCLUDED.comment, "
    "root_cause = EXCLUDED.root_cause, "
    "corrective_action = EXCLUDED.corrective_action, "
    "cost = EXCLUDED.cost, "
    "updated_at = CURRENT_TIMESTAMP "
    "RETURNING *;"
)


def _format_eval_row(row):
    r = dict(row)
    r['record_id'] = r.get('id')
    for k in ('created_at', 'updated_at', 'record_date'):
        if r.get(k):
            r[k] = str(r[k])
    for k in ('score', 'max_score', 'percentage', 'cost'):
        if r.get(k) is not None:
            r[k] = float(r[k])
    return r


def _validate_fk(cur, table_name, raw_id):
    cid = clean_str(raw_id)
    sql = _FK_QUERIES.get(table_name)
    if not cid or not sql:
        return None
    cur.execute(sql, (cid,))
    hit = cur.fetchone()
    return hit['id'] if hit else None


def get_quality_evaluations(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT to_regclass('public.quality_evaluations') AS tbl;")
        if not (cur.fetchone() or {}).get('tbl'):
            return []
        cur.execute("SELECT * FROM public.quality_evaluations ORDER BY created_at DESC;")
        return [_format_eval_row(r) for r in (cur.fetchall() or [])]


def add_quality_evaluation(payload):
    data = payload.get('data') or payload
    eval_id = clean_str(data.get('id') or data.get('record_id') or data.get('evaluation_id')) or generate_id("EVAL")
    rec_date = clean_str(data.get('record_date') or data.get('date')) or today_str()
    eval_type = clean_str(data.get('evaluation_type') or data.get('eval_type') or 'Customer')
    ent_type = clean_str(data.get('entity_type') or data.get('target_type') or 'Product')
    ent_id = clean_str(data.get('entity_id')) or None
    ent_name = clean_str(data.get('entity_name') or '')
    dept = clean_str(data.get('department') or 'الإنتاج')
    criteria = clean_str(data.get('quality_criteria') or 'معايير الجودة العامة والتنفيذ')
    metric_code = clean_str(data.get('metric_code') or 'OQS')
    score = Decimal(str(clean_num(data.get('score') if data.get('score') is not None else 5.0)))
    max_score = Decimal(str(clean_num(data.get('max_score') or 5.0)))
    if max_score <= Decimal('0'):
        max_score = Decimal('5.0')
    pct = round(float(score / max_score) * 100.0, 2)
    status = clean_str(data.get('status') or 'Active')
    severity = clean_str(data.get('severity') or 'Low')
    comment = clean_str(data.get('comment') or '')
    root_cause = clean_str(data.get('root_cause') or '')
    corr_action = clean_str(data.get('corrective_action') or '')
    resp_id = clean_str(data.get('responsible_id') or 'مدير الجودة')
    cost = Decimal(str(clean_num(data.get('cost') or 0.0)))
    mat_id = clean_str(data.get('related_material_id')) or None

    with get_db_cursor(commit=True) as cur:
        rel_prod = _validate_fk(cur, 'products', data.get('related_product_id'))
        rel_ord = _validate_fk(cur, 'orders', data.get('related_order_id'))
        rel_cust = _validate_fk(cur, 'customers', data.get('related_customer_id'))
        rel_emp = _validate_fk(cur, 'employees', data.get('related_employee_id'))
        rel_supp = _validate_fk(cur, 'suppliers', data.get('related_supplier_id'))
        cur.execute(_SQL_UPSERT_EVAL, (
            eval_id, rec_date, eval_type, ent_type, ent_id, ent_name,
            dept, rel_prod, rel_ord, rel_cust, rel_emp, rel_supp, mat_id,
            criteria, metric_code, score, max_score, pct,
            status, severity, comment, root_cause, corr_action, resp_id, cost,
        ))
        return _format_eval_row(cur.fetchone())
