# services/pg/pg_aging_reports.py
# AR (ACC-104) & AP (ACC-201) 5-Bucket Aging Engine with 100% GL Reconciliation (<= 220 lines)

from .db_pool import get_db_cursor, clean_str, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_receivables_account, resolve_payables_account
from .pg_aging_queries import query_ar_aging_rows, query_ap_aging_rows

BUCKETS = ("current", "days_1_30", "days_31_60", "days_61_90", "days_90_plus")


def _fetch_gl_balance(cur, account_id, as_of_date, is_debit_normal):
    sign_expr = "l.debit_base - l.credit_base" if is_debit_normal else "l.credit_base - l.debit_base"
    cur.execute(
        f"SELECT COALESCE(coa.opening_balance, 0.0000) "
        f"+ COALESCE(SUM({sign_expr}), 0.0000) AS gl_balance "
        f"FROM public.chart_of_accounts coa "
        f"LEFT JOIN ("
        f"  public.journal_entry_lines l "
        f"  JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no) "
        f"   AND j.status IN ('Posted', 'Reversed') AND j.entry_date <= %s::date"
        f") ON l.account_id = coa.id "
        f"WHERE coa.id = %s GROUP BY coa.id, coa.opening_balance;",
        (as_of_date, account_id),
    )
    row = cur.fetchone()
    return to_dec(row["gl_balance"]) if row else DEC_0


def _build_aging_payload(report_type, account_id, as_of_date, base_curr, party_rows, unalloc_total, gl_balance):
    totals = {k: DEC_0 for k in BUCKETS}
    open_total = DEC_0
    formatted = []
    for r in party_rows:
        bvals = {k: to_dec(r.get(k)) for k in BUCKETS}
        inv_tot = to_dec(sum(bvals.values(), DEC_0))
        unalloc = to_dec(r.get("unallocated_credits"))
        open_total = to_dec(open_total + inv_tot)
        for k in BUCKETS:
            totals[k] = to_dec(totals[k] + bvals[k])
        formatted.append({
            "party_id": r["party_id"],
            "party_name": clean_str(r.get("party_name")) or r["party_id"],
            "credit_limit": float(to_dec(r["credit_limit"])) if r.get("credit_limit") is not None else None,
            "payment_terms_days": int(r.get("payment_terms_days") or 0),
            "current": float(bvals["current"]),
            "1_30": float(bvals["days_1_30"]),
            "31_60": float(bvals["days_31_60"]),
            "61_90": float(bvals["days_61_90"]),
            "90_plus": float(bvals["days_90_plus"]),
            "total_open": float(inv_tot),
            "unallocated_credits": float(unalloc),
            "net_balance": float(to_dec(inv_tot - unalloc)),
        })

    net_subledger = to_dec(open_total - unalloc_total)
    diff = to_dec(net_subledger - gl_balance)
    return {
        "report_type": report_type,
        "as_of_date": as_of_date,
        "currency": base_curr,
        "gl_account_id": account_id,
        "buckets": {
            "Current": float(totals["current"]),
            "1-30": float(totals["days_1_30"]),
            "31-60": float(totals["days_31_60"]),
            "61-90": float(totals["days_61_90"]),
            "90+": float(totals["days_90_plus"]),
        },
        "total_open_invoices": float(open_total),
        "unallocated_credits": float(unalloc_total),
        "net_subledger_balance": float(net_subledger),
        "gl_balance": float(gl_balance),
        "gl_diff": float(diff),
        "is_reconciled": diff == DEC_0,
        "rows": formatted,
        "count": len(formatted),
    }


def _get_aging_report(report_type, params=None, cur=None):
    as_of = clean_str((params or {}).get("as_of_date") or (params or {}).get("end_date") or "") or today_str()

    def _run(c):
        base_curr = resolve_base_currency(c)
        is_ar = report_type == "AR"
        acc_id = resolve_receivables_account(c) if is_ar else resolve_payables_account(c)
        rows = query_ar_aging_rows(c, as_of, acc_id) if is_ar else query_ap_aging_rows(c, as_of, acc_id)
        unalloc_tot = to_dec(sum((to_dec(r.get("unallocated_credits")) for r in rows), DEC_0))
        gl_bal = _fetch_gl_balance(c, acc_id, as_of, is_debit_normal=is_ar)
        return _build_aging_payload(report_type, acc_id, as_of, base_curr, rows, unalloc_tot, gl_bal)

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)


def get_ar_aging_report_pg(params=None, cur=None):
    return _get_aging_report("AR", params=params, cur=cur)


def get_ap_aging_report_pg(params=None, cur=None):
    return _get_aging_report("AP", params=params, cur=cur)
