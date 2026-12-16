# services/pg/pg_consolidation_reports.py
# Wave 42 (IC1): Branch-Level & Consolidated Financial Statements with Automatic Intercompany Elimination
# Architectural Standards: Strictly <= 220 lines, Zero-Float Decimal Wire Strings, Static SQL

from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec

_IC_CATS = frozenset({"intercompany_receivable", "intercompany_payable"})
_IC_CODES = frozenset({"110", "207"})
_ACC_RULES = (
    ("asset", ("أصول", "asset"), "1"),
    ("liability", ("خصوم", "التزام", "liabilit"), "2"),
    ("equity", ("ملكية", "equity"), "3"),
    ("revenue", ("إيراد", "ايراد", "revenu"), "4"),
    ("expense", ("مصروف", "تكلفة", "expens", "cogs"), "5"),
)
_BAL_SIGN = {"asset": (1, 1), "liability": (1, -1), "equity": (1, -1), "revenue": (0, -1), "expense": (0, 1)}


def _is_ic_account(r: dict) -> bool:
    return str(r.get("account_category") or "").strip().lower() in _IC_CATS or str(r.get("code") or "").strip() in _IC_CODES


def _classify_account(atype: str, code: str) -> str:
    for bucket, tokens, prefix in _ACC_RULES:
        if code.startswith(prefix) or any(tok in atype for tok in tokens):
            return bucket
    return ""


def _parse_bool(val, default=True) -> bool:
    return default if val in (None, "") else str(val).strip().lower() in ("1", "true", "yes")


def _resolve_scope(cur, params: dict) -> tuple[str | None, bool, bool]:
    br_raw = clean_str((params or {}).get("branch_id"))
    if not br_raw or br_raw.upper() == "ALL":
        return None, True, _parse_bool((params or {}).get("eliminate_intercompany"), True)
    cur.execute("SELECT id, is_main FROM public.branches WHERE id = %s;", (br_raw,))
    br = cur.fetchone()
    if not br:
        raise ValueError(f"الفرع المطلوب غير موجود: {br_raw}")
    return br["id"], bool(br["is_main"]), False


def _fetch_scoped_movements(params: dict, *, use_start_date: bool = False, exclude_closing: bool = False) -> tuple[dict, list]:
    p = params or {}
    start_d = clean_str(p.get("start_date") or p.get("start")) or None if use_start_date else None
    end_d = clean_str(p.get("end_date") or p.get("end")) or None
    with get_db_cursor(commit=False) as cur:
        br_id, inc_opening, elim = _resolve_scope(cur, p)
        cur.execute(
            "WITH line_totals AS ("
            "  SELECT l.account_id, COALESCE(SUM(l.debit_base), 0.0000) AS total_debit, COALESCE(SUM(l.credit_base), 0.0000) AS total_credit "
            "  FROM public.journal_entry_lines l JOIN public.journal_entries j ON j.id = l.entry_id "
            "  WHERE j.status IN ('Posted', 'Reversed') "
            "    AND (%s::date IS NULL OR j.entry_date >= %s::date) AND (%s::date IS NULL OR j.entry_date <= %s::date) "
            "    AND (%s = FALSE OR COALESCE(j.ref_type, '') <> 'YearEndClosing') "
            "    AND (%s IS NULL OR COALESCE(l.branch_id, j.branch_id) = %s OR (%s = TRUE AND COALESCE(l.branch_id, j.branch_id) IS NULL)) "
            "  GROUP BY l.account_id"
            ") "
            "SELECT a.id, a.account_code AS code, a.account_name AS name, a.account_type, a.account_category, a.normal_balance, "
            "       CASE WHEN %s = TRUE THEN COALESCE(a.opening_balance, 0.0000) ELSE 0.0000 END AS opening, "
            "       COALESCE(m.total_debit, 0.0000) AS total_debit, COALESCE(m.total_credit, 0.0000) AS total_credit "
            "FROM public.chart_of_accounts a LEFT JOIN line_totals m ON m.account_id = a.id "
            "WHERE a.is_group = FALSE OR a.is_group IS NULL ORDER BY a.account_code ASC;",
            (start_d, start_d, end_d, end_d, exclude_closing, br_id, br_id, inc_opening, inc_opening),
        )
        rows = cur.fetchall() or []
    return {"scope": "branch" if br_id else "consolidated", "branch_id": br_id, "eliminate_intercompany": elim}, rows


def _compute_elimination(rows: list, active: bool) -> dict:
    due_from, due_to, elim_accts = DEC_0, DEC_0, []
    if active:
        for r in rows:
            if not _is_ic_account(r):
                continue
            op, deb, crd = to_dec(r["opening"]), to_dec(r["total_debit"]), to_dec(r["total_credit"])
            is_recv = str(r.get("account_category") or "").strip().lower() == "intercompany_receivable" or str(r.get("code")) == "110"
            bal = to_dec(op + deb - crd) if is_recv else to_dec(op + crd - deb)
            due_from = to_dec(due_from + bal) if is_recv else due_from
            due_to = due_to if is_recv else to_dec(due_to + bal)
            elim_accts.append({"code": r["code"], "name": r["name"], "eliminated_balance": str(bal)})
    diff = to_dec(abs(due_from - due_to))
    return {
        "elimination_applied": active, "due_from_eliminated": str(due_from), "due_to_eliminated": str(due_to),
        "elimination_diff": str(diff), "is_fully_eliminated": diff == DEC_0, "eliminated_accounts": elim_accts,
    }


def get_branch_or_consolidated_trial_balance(params: dict = None) -> dict:
    meta, rows = _fetch_scoped_movements(params or {}, use_start_date=False, exclude_closing=False)
    elim = _compute_elimination(rows, meta["eliminate_intercompany"])
    tb_rows, g_deb, g_crd = [], DEC_0, DEC_0
    for r in rows:
        if meta["eliminate_intercompany"] and _is_ic_account(r):
            continue
        code = str(r.get("code") or "")
        is_cr = str(r.get("normal_balance") or "").strip().lower() in ("credit", "دائن") or code[:1] in ("2", "3", "4")
        op, deb, crd = to_dec(r["opening"]), to_dec(r["total_debit"]), to_dec(r["total_credit"])
        net = to_dec((DEC_0 if is_cr else op) + deb - ((op if is_cr else DEC_0) + crd))
        db_bal, cr_bal = (net, DEC_0) if net > DEC_0 else (DEC_0, to_dec(abs(net)))
        if op != DEC_0 or deb != DEC_0 or crd != DEC_0:
            tb_rows.append({"id": r["id"], "code": code, "name": r["name"], "debit_total": str(deb), "credit_total": str(crd), "debit_balance": str(db_bal), "credit_balance": str(cr_bal)})
            g_deb, g_crd = to_dec(g_deb + db_bal), to_dec(g_crd + cr_bal)
    diff = to_dec(abs(g_deb - g_crd))
    return {
        **meta, "rows": tb_rows, "grand_total_debit_balance": str(g_deb),
        "grand_total_credit_balance": str(g_crd), "is_balanced": diff == DEC_0,
        "diff": str(diff), "elimination_summary": elim,
    }


def get_branch_or_consolidated_income_statement(params: dict = None) -> dict:
    p = params or {}
    meta, rows = _fetch_scoped_movements(p, use_start_date=True, exclude_closing=not _parse_bool(p.get("include_closing"), False))
    lists = {"revenue": [], "expense": []}
    totals = {"revenue": DEC_0, "expense": DEC_0}
    for r in rows:
        if meta["eliminate_intercompany"] and _is_ic_account(r):
            continue
        code, atype = str(r.get("code") or ""), str(r.get("account_type") or "").lower()
        bucket = _classify_account(atype, code)
        if bucket not in lists:
            continue
        deb, crd = to_dec(r["total_debit"]), to_dec(r["total_credit"])
        bal = to_dec(crd - deb) if bucket == "revenue" else to_dec(deb - crd)
        if bal != DEC_0:
            lists[bucket].append({"id": r["id"], "code": code, "name": r["name"], "amount": str(bal)})
            totals[bucket] = to_dec(totals[bucket] + bal)
    return {
        **meta, "revenues": lists["revenue"], "expenses": lists["expense"],
        "total_revenue": str(totals["revenue"]), "total_expenses": str(totals["expense"]),
        "net_profit": str(to_dec(totals["revenue"] - totals["expense"])),
    }


def get_branch_or_consolidated_balance_sheet(params: dict = None) -> dict:
    meta, rows = _fetch_scoped_movements(params or {}, use_start_date=False, exclude_closing=False)
    elim = _compute_elimination(rows, meta["eliminate_intercompany"])
    lists = {"asset": [], "liability": [], "equity": []}
    totals = {"asset": DEC_0, "liability": DEC_0, "equity": DEC_0, "revenue": DEC_0, "expense": DEC_0}
    for r in rows:
        if meta["eliminate_intercompany"] and _is_ic_account(r):
            continue
        code, atype = str(r.get("code") or ""), str(r.get("account_type") or "").lower()
        bucket = _classify_account(atype, code)
        if not bucket:
            continue
        op, deb, crd = to_dec(r["opening"]), to_dec(r["total_debit"]), to_dec(r["total_credit"])
        op_mult, net_sign = _BAL_SIGN[bucket]
        bal = to_dec((op if op_mult else DEC_0) + (deb - crd if net_sign > 0 else crd - deb))
        totals[bucket] = to_dec(totals[bucket] + bal)
        if bucket in lists and bal != DEC_0:
            lists[bucket].append({"id": r["id"], "code": code, "name": r["name"], "amount": str(bal)})
    profit = to_dec(totals["revenue"] - totals["expense"])
    tot_eq = to_dec(totals["equity"] + profit)
    tot_l_eq = to_dec(totals["liability"] + tot_eq)
    diff = to_dec(abs(totals["asset"] - tot_l_eq))
    return {
        **meta, "assets": lists["asset"], "liabilities": lists["liability"], "equity_accounts": lists["equity"],
        "total_assets": str(totals["asset"]), "total_liabilities": str(totals["liability"]),
        "period_profit": str(profit), "total_equity": str(tot_eq),
        "total_liabilities_and_equity": str(tot_l_eq),
        "is_balanced": diff == DEC_0, "diff": str(diff), "elimination_summary": elim,
    }


def get_consolidation_package(params: dict = None) -> dict:
    p = params or {}
    tb, inc, bs = get_branch_or_consolidated_trial_balance(p), get_branch_or_consolidated_income_statement(p), get_branch_or_consolidated_balance_sheet(p)
    return {
        "scope": bs["scope"], "branch_id": bs["branch_id"], "eliminate_intercompany": bs["eliminate_intercompany"],
        "elimination_summary": bs["elimination_summary"], "trial_balance": tb, "income_statement": inc, "balance_sheet": bs,
    }
