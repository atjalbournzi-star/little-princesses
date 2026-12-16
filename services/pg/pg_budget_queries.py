# services/pg/pg_budget_queries.py
# Wave 37 (BUD1): Budget Read Queries & Budget-vs-Actual Variance Reporting (<= 220 LOC)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec

_DEC_100 = Decimal("100")
_WARN_THRESHOLD = Decimal("85")

_ACTUALS_SQL = """
    SELECT jel.account_id,
           COALESCE(NULLIF(jel.cost_center_id, ''), NULLIF(e.cost_center_id, '')) AS cc_id,
           EXTRACT(MONTH FROM je.entry_date)::int AS period_month,
           COALESCE(coa.normal_balance, 'Debit') AS normal_balance,
           COALESCE(SUM(jel.debit_base), 0) AS total_debit,
           COALESCE(SUM(jel.credit_base), 0) AS total_credit
    FROM public.journal_entry_lines jel
    JOIN public.journal_entries je ON je.id = jel.entry_id AND je.tenant_id = jel.tenant_id
    JOIN public.chart_of_accounts coa ON coa.id = jel.account_id AND coa.tenant_id = jel.tenant_id
    LEFT JOIN public.expenses e
           ON je.ref_type = 'Expense' AND je.ref_id = e.id AND e.tenant_id = je.tenant_id
    WHERE LOWER(COALESCE(je.status, 'posted')) IN ('posted', 'approved', 'active')
      AND EXTRACT(YEAR FROM je.entry_date)::int = %s
      AND (%s::int IS NULL OR EXTRACT(MONTH FROM je.entry_date)::int = %s::int)
    GROUP BY jel.account_id,
             COALESCE(NULLIF(jel.cost_center_id, ''), NULLIF(e.cost_center_id, '')),
             EXTRACT(MONTH FROM je.entry_date)::int,
             COALESCE(coa.normal_balance, 'Debit');
"""

_LINES_SQL = """
    SELECT bl.id, bl.budget_id, bl.account_id, coa.account_code, coa.account_name,
           coa.account_category, COALESCE(coa.normal_balance, 'Debit') AS normal_balance,
           bl.cost_center_id, cc.name AS cost_center_name, bl.period_month,
           bl.planned_amount, bl.revised_amount, bl.notes
    FROM public.budget_lines bl
    JOIN public.chart_of_accounts coa ON coa.id = bl.account_id AND coa.tenant_id = bl.tenant_id
    LEFT JOIN public.cost_centers cc ON cc.id = bl.cost_center_id AND cc.tenant_id = bl.tenant_id
    WHERE bl.budget_id = %s
      AND (%s::int IS NULL OR bl.period_month = %s::int)
      AND (%s::text IS NULL OR bl.cost_center_id = %s::text)
    ORDER BY bl.period_month ASC, coa.account_code ASC, COALESCE(bl.cost_center_id, '') ASC;
"""


def _with_read_cursor(cur, fn):
    if cur is not None:
        return fn(cur)
    with get_db_cursor(commit=False) as c:
        return fn(c)


def _serialize_budget(row):
    d = dict(row)
    for k in ("approved_at", "created_at", "updated_at"):
        if d.get(k) is not None and hasattr(d[k], "isoformat"):
            d[k] = d[k].isoformat()
    return d


def _classify_utilization(revised, actual, util_pct):
    if revised == DEC_0:
        return "EXCEEDED" if actual > DEC_0 else "UNDER"
    if actual > revised:
        return "EXCEEDED"
    return "WARNING" if util_pct >= _WARN_THRESHOLD else "UNDER"


def query_actual_spend_maps(cur, fiscal_year, period_month=None):
    """Returns (by_cc_map, by_account_map) keyed by (account_id, cc_id, month) & (account_id, month)."""
    cur.execute(_ACTUALS_SQL, (int(fiscal_year), period_month, period_month))
    by_cc, by_acc = {}, {}
    for r in cur.fetchall():
        is_cr = str(r["normal_balance"] or "").lower() == "credit"
        net = to_dec(r["total_credit"]) - to_dec(r["total_debit"]) if is_cr else to_dec(r["total_debit"]) - to_dec(r["total_credit"])
        acc_id, cc_id, m = r["account_id"], r["cc_id"], int(r["period_month"])
        by_acc[(acc_id, m)] = by_acc.get((acc_id, m), DEC_0) + net
        if cc_id:
            by_cc[(acc_id, cc_id, m)] = by_cc.get((acc_id, cc_id, m), DEC_0) + net
    return by_cc, by_acc


def query_single_bucket_actual(cur, account_id, cost_center_id, fiscal_year, period_month):
    """Computes live GL actual net amount for one (account, optional cost_center, year, month)."""
    by_cc, by_acc = query_actual_spend_maps(cur, fiscal_year, period_month)
    if cost_center_id:
        return by_cc.get((account_id, cost_center_id, int(period_month)), DEC_0)
    return by_acc.get((account_id, int(period_month)), DEC_0)


def list_budgets(params=None, cur=None):
    params = params or {}
    fy = int(params["fiscal_year"]) if params.get("fiscal_year") else None
    st = clean_str(params.get("status")).upper() or None

    def _run(c):
        c.execute(
            """
            SELECT b.*,
                   COALESCE(agg.line_count, 0) AS line_count,
                   COALESCE(agg.total_planned, 0) AS total_planned,
                   COALESCE(agg.total_revised, 0) AS total_revised
            FROM public.budgets b
            LEFT JOIN (
                SELECT budget_id, COUNT(*)::int AS line_count,
                       SUM(planned_amount) AS total_planned, SUM(revised_amount) AS total_revised
                FROM public.budget_lines
                GROUP BY budget_id
            ) agg ON agg.budget_id = b.id
            WHERE (%s::int IS NULL OR b.fiscal_year = %s::int)
              AND (%s::text IS NULL OR b.status = %s::text)
            ORDER BY b.fiscal_year DESC, b.created_at DESC;
            """,
            (fy, fy, st, st),
        )
        return [
            {**_serialize_budget(r), "total_planned": float(to_dec(r["total_planned"])), "total_revised": float(to_dec(r["total_revised"]))}
            for r in c.fetchall()
        ]

    return _with_read_cursor(cur, _run)


def get_budget_detail(budget_id, cur=None):
    bid = clean_str(budget_id)
    if not bid:
        raise ValueError("budget_id is required")

    def _run(c):
        c.execute("SELECT * FROM public.budgets WHERE id = %s;", (bid,))
        hdr = c.fetchone()
        if not hdr:
            raise ValueError(f"Budget not found: {bid}")
        c.execute(_LINES_SQL, (bid, None, None, None, None))
        lines = [
            {**dict(r), "planned_amount": float(to_dec(r["planned_amount"])), "revised_amount": float(to_dec(r["revised_amount"]))}
            for r in c.fetchall()
        ]
        c.execute("SELECT * FROM public.budget_transfers WHERE budget_id = %s ORDER BY created_at DESC, id DESC;", (bid,))
        transfers = [
            {**dict(t), "amount": float(to_dec(t["amount"])), "created_at": t["created_at"].isoformat() if hasattr(t["created_at"], "isoformat") else t["created_at"]}
            for t in c.fetchall()
        ]
        return {"budget": _serialize_budget(hdr), "lines": lines, "transfers": transfers}

    return _with_read_cursor(cur, _run)


def get_budget_vs_actual_report(params=None, cur=None):
    """Builds CFO-grade Budget vs Actual variance report reconciled against posted GL lines."""
    params = params or {}
    bid = clean_str(params.get("budget_id")) or None
    fy = int(params["fiscal_year"]) if params.get("fiscal_year") else None
    pm = int(params["period_month"]) if params.get("period_month") else None
    cc_filter = clean_str(params.get("cost_center_id")) or None

    def _run(c):
        if bid:
            c.execute("SELECT * FROM public.budgets WHERE id = %s;", (bid,))
        else:
            c.execute(
                "SELECT * FROM public.budgets WHERE status = 'ACTIVE' AND (%s::int IS NULL OR fiscal_year = %s::int) ORDER BY fiscal_year DESC LIMIT 1;",
                (fy, fy),
            )
        hdr = c.fetchone()
        if not hdr:
            return {"budget": None, "rows": [], "summary": {"planned": 0.0, "revised": 0.0, "actual": 0.0, "variance": 0.0, "exceeded_count": 0}}

        by_cc, by_acc = query_actual_spend_maps(c, hdr["fiscal_year"], pm)
        c.execute(_LINES_SQL, (hdr["id"], pm, pm, cc_filter, cc_filter))
        rows, tot_plan, tot_rev, tot_act, exc_cnt = [], DEC_0, DEC_0, DEC_0, 0
        for r in c.fetchall():
            plan, rev = to_dec(r["planned_amount"]), to_dec(r["revised_amount"])
            m, cc_id = int(r["period_month"]), r["cost_center_id"]
            actual = by_cc.get((r["account_id"], cc_id, m), DEC_0) if cc_id else by_acc.get((r["account_id"], m), DEC_0)
            is_cr = str(r["normal_balance"] or "").lower() == "credit"
            var = (actual - rev) if is_cr else (rev - actual)
            util = ((actual / rev) * _DEC_100).quantize(Decimal("0.01")) if rev > DEC_0 else (Decimal("100.00") if actual > DEC_0 else DEC_0)
            status = _classify_utilization(rev, actual, util)
            exc_cnt += 1 if status == "EXCEEDED" else 0
            tot_plan += plan
            tot_rev += rev
            tot_act += actual
            rows.append({
                "line_id": r["id"], "account_id": r["account_id"], "account_code": r["account_code"],
                "account_name": r["account_name"], "cost_center_id": cc_id, "cost_center_name": r["cost_center_name"],
                "period_month": m, "planned_amount": float(plan), "revised_amount": float(rev),
                "actual_amount": float(actual), "variance_amount": float(var),
                "utilization_pct": float(util), "status": status,
            })
        return {
            "budget": _serialize_budget(hdr),
            "rows": rows,
            "summary": {
                "planned": float(tot_plan), "revised": float(tot_rev), "actual": float(tot_act),
                "variance": float(tot_rev - tot_act), "line_count": len(rows), "exceeded_count": exc_cnt,
            },
        }

    return _with_read_cursor(cur, _run)
