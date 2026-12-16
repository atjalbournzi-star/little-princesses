# services/pg/pg_hr_payslip_queries.py
# Wave 39 (HR3): Immutable Payslip SHA-256 Snapshots, Verification & HR Provision Queries (<= 220 LOC)

from contextlib import nullcontext
import hashlib
import json
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec


def _fmt_dec(val) -> str:
    return f"{to_dec(val or 0):.4f}"


def build_payslip_snapshot_and_hash(
    *, item_id: str, payroll_run_id: str, month: str, employee_id: str, employee_name: str,
    base_amount, piece_rate_total, incentives, deductions, advances_recovered, net_payable,
    currency: str = "YER", voucher_no: str = None, entry_no: str = None, pieces_count: int = 0,
) -> tuple:
    """Builds canonical IAS 19/IFRS payslip snapshot dict and deterministic SHA-256 verification digest."""
    snapshot = {
        "schema_version": "payslip.v1",
        "item_id": str(item_id or ""), "payroll_run_id": str(payroll_run_id or ""),
        "month": str(month or ""), "employee_id": str(employee_id or ""),
        "employee_name": str(employee_name or ""), "currency": str(currency or "YER"),
        "base_amount": _fmt_dec(base_amount), "piece_rate_total": _fmt_dec(piece_rate_total),
        "incentives": _fmt_dec(incentives), "deductions": _fmt_dec(deductions),
        "advances_recovered": _fmt_dec(advances_recovered), "net_payable": _fmt_dec(net_payable),
        "pieces_count": int(pieces_count or 0), "voucher_no": str(voucher_no or ""),
        "entry_no": str(entry_no or ""),
    }
    return snapshot, compute_snapshot_hash(snapshot)


def compute_snapshot_hash(snapshot: dict) -> str:
    canonical = json.dumps(snapshot or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_locked_payslip(item_id: str, cur=None) -> dict:
    iid = clean_str(item_id)
    if not iid:
        raise ValueError("payslip item_id is required")
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=False)
    with ctx as c:
        c.execute(
            """
            SELECT pi.*, pr.run_no, pr.month, pr.run_date, pr.status AS run_status,
                   pr.currency AS run_currency, pr.disbursed_at,
                   e.name AS employee_name, e.role AS employee_role, e.hire_date,
                   COALESCE(e.eosb_accrued_balance, 0) AS eosb_accrued_balance,
                   COALESCE(e.leave_accrued_days, 0) AS leave_accrued_days,
                   COALESCE(e.leave_accrued_balance, 0) AS leave_accrued_balance
            FROM public.payroll_items pi
            LEFT JOIN public.payroll_runs pr ON pr.id = pi.payroll_run_id
            LEFT JOIN public.employees e ON e.id = pi.employee_id
            WHERE pi.id = %s LIMIT 1;
            """,
            (iid,),
        )
        row = c.fetchone()
    if not row:
        raise ValueError(f"Payslip item not found: {iid}")
    r = dict(row)
    snap, stored_hash = r.get("payslip_snapshot"), r.get("payslip_hash")
    if not snap or not stored_hash:
        snap, computed = build_payslip_snapshot_and_hash(
            item_id=r["id"], payroll_run_id=r.get("payroll_run_id"), month=r.get("month"),
            employee_id=r.get("employee_id"), employee_name=r.get("employee_name"),
            base_amount=r.get("base_amount"), piece_rate_total=r.get("piece_rate_total"),
            incentives=r.get("incentives"), deductions=r.get("deductions"),
            advances_recovered=r.get("advances_recovered"), net_payable=r.get("net_payable"),
            currency=r.get("run_currency") or "YER", voucher_no=r.get("voucher_no"),
            entry_no=r.get("entry_no"), pieces_count=r.get("pieces_count") or 0,
        )
        integrity_valid = (stored_hash is None) or (stored_hash == computed)
        stored_hash = stored_hash or computed
    else:
        computed = compute_snapshot_hash(snap)
        col_match = (
            _fmt_dec(r.get("base_amount")) == snap.get("base_amount")
            and _fmt_dec(r.get("net_payable")) == snap.get("net_payable")
            and _fmt_dec(r.get("deductions")) == snap.get("deductions")
            and str(r.get("employee_id") or "") == str(snap.get("employee_id") or "")
        )
        integrity_valid = (stored_hash == computed) and col_match

    return {
        "item_id": r["id"], "payroll_run_id": r.get("payroll_run_id"), "run_no": r.get("run_no"),
        "month": r.get("month"), "employee_id": r.get("employee_id"), "employee_name": r.get("employee_name"),
        "employee_role": r.get("employee_role"), "payment_status": r.get("payment_status"),
        "voucher_no": r.get("voucher_no"), "entry_no": r.get("entry_no"), "snapshot": snap,
        "payslip_hash": stored_hash, "computed_hash": computed, "integrity_valid": bool(integrity_valid),
        "provisions": {
            "eosb_accrued_balance": float(to_dec(r.get("eosb_accrued_balance") or 0)),
            "leave_accrued_days": float(to_dec(r.get("leave_accrued_days") or 0)),
            "leave_accrued_balance": float(to_dec(r.get("leave_accrued_balance") or 0)),
        },
    }


def get_employee_provision_balances(params=None, cur=None) -> dict:
    """Returns per-employee EOSB & Leave provision balances plus totals reconciled to IAS 19 accounts."""
    params = params or {}
    emp_id = clean_str(params.get("employee_id")) or None
    only_active = str(params.get("active_only") or "").lower() in ("1", "true", "yes")
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=False)
    with ctx as c:
        c.execute(
            """
            SELECT id, name, full_name, role, salary, currency, hire_date, status,
                   COALESCE(annual_leave_days, 30.00) AS annual_leave_days,
                   COALESCE(eosb_accrued_balance, 0) AS eosb_accrued_balance,
                   COALESCE(leave_accrued_days, 0) AS leave_accrued_days,
                   COALESCE(leave_accrued_balance, 0) AS leave_accrued_balance
            FROM public.employees
            WHERE (%s::text IS NULL OR id = %s::text)
              AND (%s = FALSE OR status IN ('Active', 'active', 'نشط'))
            ORDER BY id ASC;
            """,
            (emp_id, emp_id, only_active),
        )
        fetched = c.fetchall()
    rows, tot_eosb, tot_leave = [], DEC_0, DEC_0
    for r in fetched:
        eb, lb = to_dec(r["eosb_accrued_balance"]), to_dec(r["leave_accrued_balance"])
        tot_eosb += eb
        tot_leave += lb
        rows.append({
            "employee_id": r["id"], "name": r["name"], "role": r["role"],
            "salary": float(to_dec(r["salary"])), "currency": r["currency"],
            "hire_date": str(r["hire_date"]) if r.get("hire_date") else None,
            "status": r["status"], "annual_leave_days": float(to_dec(r["annual_leave_days"])),
            "eosb_accrued_balance": float(eb), "leave_accrued_days": float(to_dec(r["leave_accrued_days"])),
            "leave_accrued_balance": float(lb),
        })
    return {
        "employees": rows,
        "summary": {
            "employee_count": len(rows), "total_eosb_provision": float(tot_eosb),
            "total_leave_provision": float(tot_leave), "total_combined_provision": float(tot_eosb + tot_leave),
        },
    }


def list_hr_accrual_entries(params=None, cur=None) -> list:
    params = params or {}
    period_key = clean_str(params.get("period_key")) or None
    emp_id = clean_str(params.get("employee_id")) or None
    acc_type = clean_str(params.get("accrual_type")).upper() or None
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=False)
    with ctx as c:
        c.execute(
            """
            SELECT h.*, e.name AS employee_name
            FROM public.hr_accrual_entries h
            JOIN public.employees e ON e.id = h.employee_id
            WHERE (%s::text IS NULL OR h.period_key = %s::text)
              AND (%s::text IS NULL OR h.employee_id = %s::text)
              AND (%s::text IS NULL OR h.accrual_type = %s::text)
            ORDER BY h.created_at DESC, h.id DESC;
            """,
            (period_key, period_key, emp_id, emp_id, acc_type, acc_type),
        )
        fetched = c.fetchall()
    out = []
    for r in fetched:
        d = dict(r)
        d["service_months"] = float(to_dec(d["service_months"]))
        d["days_delta"] = float(to_dec(d["days_delta"]))
        d["amount_base"] = float(to_dec(d["amount_base"]))
        if hasattr(d.get("created_at"), "isoformat"):
            d["created_at"] = d["created_at"].isoformat()
        out.append(d)
    return out
