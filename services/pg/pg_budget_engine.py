# services/pg/pg_budget_engine.py
# Wave 37 (BUD1): Budget Lifecycle, Deadlock-Free Transfers & Expense Control Guard (<= 220 LOC)

import uuid
from datetime import date, datetime
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .pg_audit import log_audit_event
from .pg_budget_queries import query_single_bucket_actual

_VALID_MODES = {"OFF", "ADVISORY", "HARD_BLOCK"}


def _new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def _with_write_cursor(cur, fn, audit_cb=None):
    if cur is not None:
        return fn(cur)
    with get_db_cursor(commit=True) as c:
        res = fn(c)
    if audit_cb is not None:
        audit_cb(res)
    return res


def _parse_year_month(tx_date):
    if isinstance(tx_date, (date, datetime)):
        return tx_date.year, tx_date.month
    raw = clean_str(tx_date)
    if len(raw) >= 7 and raw[4] == "-":
        return int(raw[:4]), int(raw[5:7])
    today = date.today()
    return today.year, today.month


def _upsert_lines_on_cursor(cur, budget_id, lines):
    saved = []
    for item in lines:
        acc_id, cc_id = clean_str(item.get("account_id")), clean_str(item.get("cost_center_id")) or None
        pm, planned = int(item.get("period_month") or 0), to_dec(item.get("planned_amount") or 0)
        revised = to_dec(item.get("revised_amount")) if item.get("revised_amount") is not None else planned
        if not acc_id or pm < 1 or pm > 12 or planned < DEC_0 or revised < DEC_0:
            raise ValueError("Invalid budget line: account_id, period_month (1..12), and non-negative amounts required")
        cur.execute("SELECT id, is_postable FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
        coa = cur.fetchone()
        if not coa or not coa["is_postable"]:
            raise ValueError(f"Budget account must exist and be postable: {acc_id}")
        if cc_id:
            cur.execute("SELECT id FROM public.cost_centers WHERE id = %s;", (cc_id,))
            if not cur.fetchone():
                raise ValueError(f"Cost center not found: {cc_id}")
        cur.execute(
            "SELECT id FROM public.budget_lines WHERE budget_id = %s AND account_id = %s "
            "AND COALESCE(cost_center_id, '__ALL__') = COALESCE(%s, '__ALL__') AND period_month = %s FOR UPDATE;",
            (budget_id, acc_id, cc_id, pm),
        )
        existing, notes = cur.fetchone(), clean_str(item.get("notes")) or None
        if existing:
            cur.execute("UPDATE public.budget_lines SET planned_amount = %s, revised_amount = %s, notes = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING id;", (planned, revised, notes, existing["id"]))
        else:
            lid = clean_str(item.get("id")) or _new_id("BDL")
            cur.execute("INSERT INTO public.budget_lines (id, budget_id, account_id, cost_center_id, period_month, planned_amount, revised_amount, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;", (lid, budget_id, acc_id, cc_id, pm, planned, revised, notes))
        line_id = cur.fetchone()["id"]
        saved.append({"id": line_id, "account_id": acc_id, "cost_center_id": cc_id, "period_month": pm, "planned_amount": float(planned), "revised_amount": float(revised)})
    return saved


def create_budget(payload, actor=None, cur=None):
    data = payload or {}
    code, name = clean_str(data.get("budget_code")), clean_str(data.get("name"))
    fy, mode = int(data.get("fiscal_year") or 0), clean_str(data.get("control_mode") or "ADVISORY").upper()
    if not code or not name or fy < 2020 or fy > 2100 or mode not in _VALID_MODES:
        raise ValueError("Invalid budget payload: budget_code, name, fiscal_year (2020..2100), and valid control_mode required")

    def _run(c):
        bid = clean_str(data.get("id")) or _new_id("BUD")
        curr = clean_str(data.get("currency")) or resolve_base_currency(c)
        c.execute("INSERT INTO public.budgets (id, budget_code, name, fiscal_year, control_mode, status, currency, notes, created_by) VALUES (%s, %s, %s, %s, %s, 'DRAFT', %s, %s, %s) RETURNING id;", (bid, code, name, fy, mode, curr, clean_str(data.get("notes")) or None, actor))
        return {"id": bid, "budget_code": code, "fiscal_year": fy, "control_mode": mode, "status": "DRAFT", "lines": _upsert_lines_on_cursor(c, bid, data.get("lines") or [])}

    return _with_write_cursor(cur, _run, lambda r: log_audit_event("budgets", r["id"], "CREATE", new_values={"budget_code": code, "fiscal_year": fy, "control_mode": mode}, document_no=code))


def upsert_budget_lines(payload, actor=None, cur=None):
    data = payload or {}
    bid, lines = clean_str(data.get("budget_id")), data.get("lines") or ([data] if data.get("account_id") else [])
    if not bid or not lines:
        raise ValueError("budget_id and non-empty lines are required")

    def _run(c):
        c.execute("SELECT id, status FROM public.budgets WHERE id = %s FOR UPDATE;", (bid,))
        hdr = c.fetchone()
        if not hdr or hdr["status"] == "CLOSED":
            raise ValueError(f"Budget not found or CLOSED: {bid}")
        return {"budget_id": bid, "lines": _upsert_lines_on_cursor(c, bid, lines)}

    return _with_write_cursor(cur, _run)


def activate_budget(payload, actor=None, cur=None):
    data = payload or {}
    bid, mode = clean_str(data.get("budget_id")), clean_str(data.get("control_mode")).upper() or None
    if mode and mode not in _VALID_MODES:
        raise ValueError(f"Invalid control_mode: {mode}")

    def _run(c):
        c.execute("SELECT id, budget_code, fiscal_year, status, control_mode FROM public.budgets WHERE id = %s FOR UPDATE;", (bid,))
        hdr = c.fetchone()
        if not hdr or hdr["status"] == "CLOSED":
            raise ValueError(f"Budget not found or CLOSED: {bid}")
        c.execute("SELECT id FROM public.budgets WHERE fiscal_year = %s AND status = 'ACTIVE' AND id <> %s;", (hdr["fiscal_year"], bid))
        if c.fetchone():
            raise ValueError(f"An ACTIVE budget already exists for fiscal year {hdr['fiscal_year']}")
        new_mode = mode or hdr["control_mode"]
        c.execute("UPDATE public.budgets SET status = 'ACTIVE', control_mode = %s, approved_by = %s, approved_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_mode, actor, bid))
        return {"id": bid, "fiscal_year": hdr["fiscal_year"], "status": "ACTIVE", "control_mode": new_mode, "budget_code": hdr["budget_code"]}

    return _with_write_cursor(cur, _run, lambda r: log_audit_event("budgets", bid, "ACTIVATE", new_values={"status": "ACTIVE", "control_mode": r["control_mode"]}, document_no=r["budget_code"]))


def update_budget_control_mode(payload, actor=None, cur=None):
    data = payload or {}
    bid, mode = clean_str(data.get("budget_id")), clean_str(data.get("control_mode")).upper()
    if not bid or mode not in _VALID_MODES:
        raise ValueError("budget_id and valid control_mode (OFF, ADVISORY, HARD_BLOCK) are required")

    def _run(c):
        c.execute("UPDATE public.budgets SET control_mode = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND status <> 'CLOSED' RETURNING id, control_mode;", (mode, bid))
        row = c.fetchone()
        if not row:
            raise ValueError(f"Budget not found or CLOSED: {bid}")
        return {"id": row["id"], "control_mode": row["control_mode"]}

    return _with_write_cursor(cur, _run)


def transfer_budget_allocation(payload, actor=None, cur=None):
    """Atomic zero-sum budget transfer locking lines in deterministic ascending ID order."""
    data = payload or {}
    bid, from_id, to_id = clean_str(data.get("budget_id")), clean_str(data.get("from_line_id")), clean_str(data.get("to_line_id"))
    amt = to_dec(data.get("amount") or 0)
    if not bid or not from_id or not to_id or from_id == to_id or amt <= DEC_0:
        raise ValueError("Valid budget_id, distinct from_line_id/to_line_id, and positive amount are required")

    def _run(c):
        c.execute("SELECT id, status FROM public.budgets WHERE id = %s;", (bid,))
        hdr = c.fetchone()
        if not hdr or hdr["status"] == "CLOSED":
            raise ValueError("Budget not found or CLOSED")
        lock_ids = sorted([from_id, to_id])
        c.execute("SELECT id, budget_id, revised_amount FROM public.budget_lines WHERE id IN (%s, %s) ORDER BY id ASC FOR UPDATE;", (lock_ids[0], lock_ids[1]))
        locked = {r["id"]: r for r in c.fetchall()}
        if len(locked) != 2 or locked[from_id]["budget_id"] != bid or locked[to_id]["budget_id"] != bid:
            raise ValueError("Both budget lines must exist inside the target budget")
        from_rev, to_rev = to_dec(locked[from_id]["revised_amount"]), to_dec(locked[to_id]["revised_amount"])
        if from_rev < amt:
            raise ValueError(f"INSUFFICIENT_BUDGET_LINE: available={from_rev}, requested={amt}")
        new_from, new_to, tx_id = from_rev - amt, to_rev + amt, _new_id("BTR")
        c.execute("UPDATE public.budget_lines SET revised_amount = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_from, from_id))
        c.execute("UPDATE public.budget_lines SET revised_amount = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_to, to_id))
        c.execute("INSERT INTO public.budget_transfers (id, budget_id, from_line_id, to_line_id, amount, reason, created_by) VALUES (%s, %s, %s, %s, %s, %s, %s);", (tx_id, bid, from_id, to_id, amt, clean_str(data.get("reason")) or None, actor))
        return {"transfer_id": tx_id, "budget_id": bid, "from_line_id": from_id, "to_line_id": to_id, "amount": float(amt), "from_revised": float(new_from), "to_revised": float(new_to)}

    return _with_write_cursor(cur, _run, lambda r: log_audit_event("budget_transfers", r["transfer_id"], "TRANSFER", new_values={"from": from_id, "to": to_id, "amount": float(amt)}, document_no=r["transfer_id"]))


def check_budget_control(cur, account_id, cost_center_id, tx_date, add_base_amount):
    """Pre-posting budget gate (OFF/ADVISORY/HARD_BLOCK) with FOR UPDATE serialization."""
    add_amt = to_dec(add_base_amount or 0)
    if not account_id or add_amt <= DEC_0:
        return None
    fy, pm = _parse_year_month(tx_date)
    cur.execute("SELECT id, budget_code, control_mode FROM public.budgets WHERE fiscal_year = %s AND status = 'ACTIVE' AND control_mode <> 'OFF' LIMIT 1;", (fy,))
    bud = cur.fetchone()
    if not bud:
        return None
    cc = clean_str(cost_center_id) or None
    cur.execute(
        "SELECT id, cost_center_id, revised_amount FROM public.budget_lines "
        "WHERE budget_id = %s AND account_id = %s AND period_month = %s AND (cost_center_id = %s OR cost_center_id IS NULL) "
        "ORDER BY CASE WHEN cost_center_id IS NOT NULL THEN 0 ELSE 1 END ASC LIMIT 1 FOR UPDATE;",
        (bud["id"], account_id, pm, cc),
    )
    line = cur.fetchone()
    if not line:
        return None
    actual_before = query_single_bucket_actual(cur, account_id, line["cost_center_id"], fy, pm)
    revised = to_dec(line["revised_amount"])
    projected = actual_before + add_amt
    if projected <= revised:
        return None
    over = projected - revised
    if bud["control_mode"] == "HARD_BLOCK":
        raise ValueError(f"BUDGET_EXCEEDED: budget={bud['budget_code']} account={account_id} revised={revised} projected={projected} over={over}")
    return {"budget_id": bud["id"], "budget_code": bud["budget_code"], "line_id": line["id"], "control_mode": bud["control_mode"], "revised_amount": float(revised), "actual_before": float(actual_before), "requested_amount": float(add_amt), "projected_amount": float(projected), "over_amount": float(over)}
