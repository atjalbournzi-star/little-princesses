# services/pg/pg_hr_accruals_engine.py
# Wave 39 (HR3 / IAS 19): Monthly EOSB & Annual Leave Accrual Calculation & Atomic GL Posting (<= 220 LOC)

import calendar
from contextlib import nullcontext
import datetime
import uuid
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_exchange_rate
from .journal_lines_helper import post_journal_entry_atomic
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open

_DEC_12 = Decimal("12")
_DEC_30 = Decimal("30")
_ACTIVE_STATUSES = ("Active", "active", "نشط")


def _parse_period_end(period_key: str) -> tuple:
    raw = clean_str(period_key)
    if len(raw) != 7 or raw[4] != "-":
        raise ValueError("period_key must be formatted as YYYY-MM")
    yr, mo = int(raw[:4]), int(raw[5:7])
    if mo < 1 or mo > 12:
        raise ValueError("period_key month must be between 01 and 12")
    return raw, datetime.date(yr, mo, calendar.monthrange(yr, mo)[1])


def _compute_service_months(hire_date, period_end: datetime.date) -> Decimal:
    if not hire_date:
        return Decimal("1.00")
    if isinstance(hire_date, str):
        hire_date = datetime.date.fromisoformat(hire_date[:10])
    if hire_date > period_end:
        return DEC_0
    months = (period_end.year - hire_date.year) * 12 + (period_end.month - hire_date.month) + 1
    return Decimal(max(1, months)).quantize(Decimal("0.01"))


def _calc_employee_monthly_accruals(emp: dict, period_end: datetime.date, rate: Decimal, factor_first_5y: Decimal, factor_after_5y: Decimal) -> dict:
    salary_base = to_dec(to_dec(emp.get("salary") or 0) * rate)
    svc_months = _compute_service_months(emp.get("hire_date"), period_end)
    if salary_base <= DEC_0 or svc_months <= DEC_0:
        return {"eligible": False, "service_months": svc_months, "eosb_base": DEC_0, "leave_days": DEC_0, "leave_base": DEC_0}
    annual_factor = factor_first_5y if svc_months <= Decimal("60") else factor_after_5y
    eosb_base = to_dec((salary_base * annual_factor) / _DEC_12)
    annual_leave = to_dec(emp.get("annual_leave_days") if emp.get("annual_leave_days") is not None else Decimal("30.00"))
    leave_days = (annual_leave / _DEC_12).quantize(Decimal("0.01"))
    leave_base = to_dec((salary_base / _DEC_30) * leave_days) if leave_days > DEC_0 else DEC_0
    return {"eligible": True, "service_months": svc_months, "eosb_base": eosb_base, "leave_days": leave_days, "leave_base": leave_base}


def _resolve_ias19_accounts(cur) -> tuple:
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE id IN ('ACC-205', 'ACC-206', 'ACC-511') AND is_postable = TRUE;")
    missing = {"ACC-205", "ACC-206", "ACC-511"} - {r["id"] for r in cur.fetchall()}
    if missing:
        raise ValueError(f"Missing IAS 19 COA accounts (apply migration 044): {sorted(missing)}")
    return "ACC-511", "ACC-205", "ACC-206"


def run_monthly_hr_accruals(payload, actor=None, cur=None) -> dict:
    """Computes & posts monthly IAS 19 EOSB + Annual Leave accruals with duplicate prevention & ASC locking."""
    data = (payload or {}).get("data") or (payload or {})
    period_key, period_end = _parse_period_end(data.get("period_key") or data.get("month"))
    emp_filter = clean_str(data.get("employee_id")) or None
    cost_center_id = clean_str(data.get("cost_center_id")) or None
    factor_5y = to_dec(data.get("first_5y_factor") if data.get("first_5y_factor") is not None else Decimal("0.5"))
    factor_after = to_dec(data.get("after_5y_factor") if data.get("after_5y_factor") is not None else Decimal("1.0"))
    if factor_5y < DEC_0 or factor_after < DEC_0:
        raise ValueError("EOSB accrual factors must be non-negative")

    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        assert_period_open(c, period_end.isoformat())
        exp_acc, eosb_acc, leave_acc = _resolve_ias19_accounts(c)
        base_curr = resolve_base_currency(c)
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))

        c.execute(
            """
            SELECT id, name, salary, currency, hire_date, status,
                   COALESCE(annual_leave_days, 30.00) AS annual_leave_days,
                   COALESCE(eosb_accrued_balance, 0) AS eosb_accrued_balance,
                   COALESCE(leave_accrued_days, 0) AS leave_accrued_days,
                   COALESCE(leave_accrued_balance, 0) AS leave_accrued_balance
            FROM public.employees
            WHERE status = ANY(%s) AND (%s::text IS NULL OR id = %s::text)
            ORDER BY id ASC FOR UPDATE;
            """,
            (list(_ACTIVE_STATUSES), emp_filter, emp_filter),
        )
        employees = [dict(r) for r in c.fetchall()]
        if not employees:
            raise ValueError("No eligible active employees found for monthly HR accrual")

        c.execute(
            "SELECT employee_id, accrual_type FROM public.hr_accrual_entries "
            "WHERE period_key = %s AND employee_id = ANY(%s) AND status = 'POSTED' AND entry_kind = 'ACCRUAL';",
            (period_key, [e["id"] for e in employees]),
        )
        already = {(r["employee_id"], r["accrual_type"]) for r in c.fetchall()}
        if already:
            raise ValueError(f"DUPLICATE_ACCRUAL_PERIOD: IAS 19 accrual already posted for {period_key} ({len(already)} entries)")

        staged, tot_eosb, tot_leave = [], DEC_0, DEC_0
        for emp in employees:
            ecurr = clean_str(emp.get("currency") or base_curr)
            rate = to_dec(resolve_exchange_rate(c, ecurr, 1.0)) if ecurr != base_curr else Decimal("1")
            rate = rate if rate > DEC_0 else Decimal("1")
            calc = _calc_employee_monthly_accruals(emp, period_end, rate, factor_5y, factor_after)
            if not calc["eligible"]:
                continue
            tot_eosb = to_dec(tot_eosb + calc["eosb_base"])
            tot_leave = to_dec(tot_leave + calc["leave_base"])
            staged.append((emp, calc))

        total_exp = to_dec(tot_eosb + tot_leave)
        if total_exp <= DEC_0:
            raise ValueError(f"Zero accrual amount computed for period {period_key}")

        jv_id = generate_id("JVHR")
        jv_no = f"JV-IAS19-{period_key.replace('-', '')}-{uuid.uuid4().hex[:4].upper()}"
        jv_lines = [(exp_acc, f"مصروف مخصصات الموظفين (IAS 19) لشهر {period_key}", total_exp, DEC_0, total_exp, DEC_0)]
        if tot_eosb > DEC_0:
            jv_lines.append((eosb_acc, f"مخصص مكافأة نهاية الخدمة لشهر {period_key}", DEC_0, tot_eosb, DEC_0, tot_eosb))
        if tot_leave > DEC_0:
            jv_lines.append((leave_acc, f"مخصص الإجازات السنوية لشهر {period_key}", DEC_0, tot_leave, DEC_0, tot_leave))

        post_journal_entry_atomic(
            c, entry_id=jv_id, entry_no=jv_no, entry_date=period_end.isoformat(),
            description=f"قيد استحقاق مخصصات الموظفين (IAS 19) لشهر {period_key}",
            debit_account_id=exp_acc, credit_account_id=(eosb_acc if tot_eosb > DEC_0 else leave_acc),
            amount=total_exp, base_amount=total_exp, ref_type="HRAccrual", ref_id=period_key,
            currency=base_curr, exchange_rate=Decimal("1"), notes=clean_str(data.get("notes") or f"IAS 19 {period_key}"),
            created_by=uid, lines=jv_lines,
        )

        created_entries = []
        for emp, calc in staged:
            if calc["eosb_base"] > DEC_0:
                eid = generate_id("HRA")
                c.execute(
                    "INSERT INTO public.hr_accrual_entries (id, period_key, employee_id, accrual_type, entry_kind, service_months, days_delta, amount_base, cost_center_id, journal_entry_id, status, notes, created_by) "
                    "VALUES (%s, %s, %s, 'EOSB', 'ACCRUAL', %s, 0, %s, %s, %s, 'POSTED', %s, %s);",
                    (eid, period_key, emp["id"], calc["service_months"], calc["eosb_base"], cost_center_id, jv_id, f"EOSB accrual {period_key}", uid),
                )
                created_entries.append({"id": eid, "employee_id": emp["id"], "type": "EOSB", "amount_base": float(calc["eosb_base"])})
            if calc["leave_base"] > DEC_0:
                lid = generate_id("HRA")
                c.execute(
                    "INSERT INTO public.hr_accrual_entries (id, period_key, employee_id, accrual_type, entry_kind, service_months, days_delta, amount_base, cost_center_id, journal_entry_id, status, notes, created_by) "
                    "VALUES (%s, %s, %s, 'LEAVE', 'ACCRUAL', %s, %s, %s, %s, %s, 'POSTED', %s, %s);",
                    (lid, period_key, emp["id"], calc["service_months"], calc["leave_days"], calc["leave_base"], cost_center_id, jv_id, f"Leave accrual {period_key}", uid),
                )
                created_entries.append({"id": lid, "employee_id": emp["id"], "type": "LEAVE", "days_delta": float(calc["leave_days"]), "amount_base": float(calc["leave_base"])})
            c.execute(
                "UPDATE public.employees SET eosb_accrued_balance = eosb_accrued_balance + %s, "
                "leave_accrued_days = leave_accrued_days + %s, leave_accrued_balance = leave_accrued_balance + %s, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
                (calc["eosb_base"], calc["leave_days"], calc["leave_base"], emp["id"]),
            )

        refresh_chart_balances_atomic(c)
        log_audit_event(
            "hr_accrual_entries", period_key, "POST_ACCRUAL", user_id=uid, document_no=jv_no,
            new_values={"period_key": period_key, "employees": len(staged), "eosb": float(tot_eosb), "leave": float(tot_leave)},
            details=f"IAS 19 monthly accrual posted for {period_key}", cur=c,
        )
        return {
            "period_key": period_key, "journal_entry_id": jv_id, "entry_no": jv_no,
            "employee_count": len(staged), "total_eosb_base": float(tot_eosb),
            "total_leave_base": float(tot_leave), "total_expense_base": float(total_exp),
            "entries": created_entries,
        }
