# services/pg/pg_treasury_queries.py
# Read-Only Queries for Cheques Portfolio & Bank Reconciliations (JSON-safe Decimal/Date formatting)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str


def _serialize_row(r):
    out = {}
    for k, v in dict(r).items():
        if isinstance(v, Decimal):
            out[k] = float(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def get_cheques_pg(params=None):
    """جلب حافظة الشيكات مع أسماء الحسابات والعملاء وملخص الحالات"""
    p = params or {}
    status = clean_str(p.get("status") or "")
    search = clean_str(p.get("search") or "")
    clauses, args = [], []
    if status and status.lower() != "all":
        clauses.append("c.status = %s")
        args.append(status)
    if search:
        clauses.append("(c.cheque_no ILIKE %s OR c.cheque_number ILIKE %s OR c.drawer_name ILIKE %s OR c.bank_name ILIKE %s)")
        like = f"%{search}%"
        args.extend([like, like, like, like])
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            f"""
            SELECT c.*,
                   cu.name AS customer_name,
                   ba.account_code AS bank_account_code,
                   ba.account_name AS bank_account_name,
                   ca.account_code AS counter_account_code,
                   ca.account_name AS counter_account_name
            FROM public.cheques c
            LEFT JOIN public.customers cu ON cu.id = c.customer_id
            LEFT JOIN public.chart_of_accounts ba ON ba.id = c.bank_account_id
            LEFT JOIN public.chart_of_accounts ca ON ca.id = c.counter_account_id
            {where_sql}
            ORDER BY c.issue_date DESC, c.created_at DESC;
            """,  # nosec B608
            tuple(args),
        )
        return [_serialize_row(r) for r in (cur.fetchall() or [])]


def get_bank_reconciliations_pg(params=None):
    """جلب سجل التسويات البنكية مع سطور كشوف الحسابات المرتبطة"""
    p = params or {}
    bank_id = clean_str(p.get("bank_account_id") or "")
    status = clean_str(p.get("status") or "")
    clauses, args = [], []
    if bank_id:
        clauses.append("r.bank_account_id = %s")
        args.append(bank_id)
    if status and status.lower() != "all":
        clauses.append("r.status = %s")
        args.append(status)
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            f"""
            SELECT r.*,
                   ba.account_code AS bank_account_code,
                   ba.account_name AS bank_account_name
            FROM public.bank_reconciliations r
            LEFT JOIN public.chart_of_accounts ba ON ba.id = r.bank_account_id
            {where_sql}
            ORDER BY r.statement_date DESC, r.created_at DESC;
            """,  # nosec B608
            tuple(args),
        )
        recs = [_serialize_row(r) for r in (cur.fetchall() or [])]
        if not recs:
            return []
        rec_ids = [r["id"] for r in recs]
        cur.execute(
            """
            SELECT * FROM public.bank_statement_lines
            WHERE reconciliation_id = ANY(%s)
            ORDER BY line_date ASC, id ASC;
            """,
            (rec_ids,),
        )
        by_rec = {}
        for ln in (cur.fetchall() or []):
            s = _serialize_row(ln)
            by_rec.setdefault(s["reconciliation_id"], []).append(s)
        for r in recs:
            r["lines"] = by_rec.get(r["id"], [])
        return recs