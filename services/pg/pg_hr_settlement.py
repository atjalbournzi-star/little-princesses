# services/pg/pg_hr_settlement.py
# Wave 39 (HR3 / IAS 19): EOSB Final Settlement, Leave Encashment, Variance Handling & FIFO Advance Offset (<= 220 LOC)

from contextlib import nullcontext
import uuid
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, today_str, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_account_id, resolve_leaf_account
from .journal_lines_helper import post_journal_entry_atomic
from .pg_advances import settle_employee_advances_fifo
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open, assert_sufficient_cash_balance


def _query_open_advances(cur, emp_id: str, emp_name: str) -> Decimal:
    cur.execute(
        """
        SELECT COALESCE(SUM(COALESCE(remaining_amount, amount)), 0) AS total_open
        FROM public.employee_advances
        WHERE (employee_id = %s OR employee_name = %s)
          AND LOWER(COALESCE(status, 'active')) NOT IN ('settled', 'deducted', 'closed', 'cancelled')
          AND COALESCE(remaining_amount, amount) > 0;
        """,
        (emp_id, emp_name),
    )
    row = cur.fetchone()
    return to_dec((row or {}).get("total_open") or 0)


def _compute_settlement_components(emp: dict, stype: str, data: dict) -> dict:
    eosb_prov = to_dec(emp.get("eosb_accrued_balance") or 0)
    leave_days_avail = to_dec(emp.get("leave_accrued_days") or 0)
    leave_prov = to_dec(emp.get("leave_accrued_balance") or 0)

    if stype == "LEAVE_ENCASHMENT":
        req_days = to_dec(data.get("leave_days") if data.get("leave_days") is not None else leave_days_avail)
        if req_days <= DEC_0 or req_days > leave_days_avail:
            raise ValueError(f"NEGATIVE_LEAVE_BLOCKED: requested={req_days}, available={leave_days_avail}")
        ratio = (req_days / leave_days_avail) if leave_days_avail > DEC_0 else DEC_0
        leave_clear = to_dec(leave_prov * ratio) if req_days < leave_days_avail else leave_prov
        gross_leave = to_dec(data.get("leave_entitlement")) if data.get("leave_entitlement") is not None else leave_clear
        if gross_leave < DEC_0:
            raise ValueError("leave_entitlement must be non-negative")
        return {
            "eosb_clear": DEC_0, "leave_clear": leave_clear, "leave_days_clear": req_days,
            "gross_eosb": DEC_0, "gross_leave": gross_leave, "deactivate": False,
        }

    include_leave = bool(data.get("include_leave", True))
    leave_clear = leave_prov if include_leave else DEC_0
    leave_days_clear = leave_days_avail if include_leave else DEC_0
    gross_eosb = to_dec(data.get("eosb_entitlement")) if data.get("eosb_entitlement") is not None else eosb_prov
    gross_leave = to_dec(data.get("leave_entitlement")) if data.get("leave_entitlement") is not None else leave_clear
    if gross_eosb < DEC_0 or gross_leave < DEC_0:
        raise ValueError("Settlement entitlement amounts must be non-negative")
    return {
        "eosb_clear": eosb_prov, "leave_clear": leave_clear, "leave_days_clear": leave_days_clear,
        "gross_eosb": gross_eosb, "gross_leave": gross_leave, "deactivate": bool(data.get("deactivate_employee", True)),
    }


def settle_employee_benefits(payload, actor=None, cur=None) -> dict:
    """Settles EOSB and/or Leave provisions with IAS 19 surplus/deficit recognition & FIFO advance offset."""
    data = (payload or {}).get("data") or (payload or {})
    emp_id = clean_str(data.get("employee_id"))
    if not emp_id:
        raise ValueError("employee_id is required for HR benefit settlement")
    stype = clean_str(data.get("settlement_type") or "EOSB_FINAL").upper()
    if stype not in ("EOSB_FINAL", "LEAVE_ENCASHMENT"):
        raise ValueError("settlement_type must be EOSB_FINAL or LEAVE_ENCASHMENT")
    settle_date = clean_str(data.get("date") or data.get("settlement_date")) or today_str()
    period_key = settle_date[:7]
    offset_advances = bool(data.get("offset_advances", stype == "EOSB_FINAL"))
    cost_center_id = clean_str(data.get("cost_center_id")) or None

    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        assert_period_open(c, settle_date)
        base_curr = resolve_base_currency(c)
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))

        c.execute(
            "SELECT id, name, salary, currency, status, "
            "COALESCE(eosb_accrued_balance, 0) AS eosb_accrued_balance, "
            "COALESCE(leave_accrued_days, 0) AS leave_accrued_days, "
            "COALESCE(leave_accrued_balance, 0) AS leave_accrued_balance "
            "FROM public.employees WHERE id = %s FOR UPDATE;",
            (emp_id,),
        )
        emp = c.fetchone()
        if not emp:
            raise ValueError(f"Employee not found: {emp_id}")
        emp = dict(emp)
        comp = _compute_settlement_components(emp, stype, data)

        total_prov_clear = to_dec(comp["eosb_clear"] + comp["leave_clear"])
        total_gross = to_dec(comp["gross_eosb"] + comp["gross_leave"])
        if total_prov_clear <= DEC_0 and total_gross <= DEC_0:
            raise ValueError("No accrued provision or entitlement to settle for this employee")

        cash_acc = resolve_leaf_account(c, resolve_account_id(c, data.get("cash_account_id") or data.get("account_id") or "ACC-101", "ACC-101-1", currency=base_curr), base_curr)
        adv_acc = resolve_leaf_account(c, resolve_account_id(c, "ACC-107", "ACC-107"), base_curr)
        exp_acc, eosb_acc, leave_acc = "ACC-511", "ACC-205", "ACC-206"

        adv_offset = min(_query_open_advances(c, emp["id"], emp["name"]), total_gross) if (offset_advances and total_gross > DEC_0) else DEC_0
        net_cash = to_dec(total_gross - adv_offset)
        if net_cash > DEC_0:
            assert_sufficient_cash_balance(c, cash_acc, net_cash)

        pay_id, pay_no = None, None
        if net_cash > DEC_0:
            pay_id, pay_no = generate_id("PAYHR"), f"PV-HR-{uuid.uuid4().hex[:8].upper()}"
            c.execute(
                "INSERT INTO public.payments (id, payment_no, payment_type, amount, currency, exchange_rate, "
                "base_amount, payment_method, reference_no, account_id, date, status, notes, party_name, target_account_id, created_by) "
                "VALUES (%s, %s, 'Payment', %s, %s, 1, %s, %s, %s, %s, %s, 'Confirmed', %s, %s, %s, %s);",
                (pay_id, pay_no, net_cash, base_curr, net_cash, clean_str(data.get("payment_method") or "Cash"),
                 emp["id"], cash_acc, settle_date, f"تصفية مستحقات {stype}: {emp['name']}", emp["name"],
                 eosb_acc if comp["eosb_clear"] > DEC_0 else leave_acc, uid),
            )

        jv_lines = []
        if comp["eosb_clear"] > DEC_0:
            jv_lines.append((eosb_acc, f"إقفال مخصص نهاية الخدمة: {emp['name']}", comp["eosb_clear"], DEC_0, comp["eosb_clear"], DEC_0))
        if comp["leave_clear"] > DEC_0:
            jv_lines.append((leave_acc, f"إقفال مخصص الإجازات: {emp['name']}", comp["leave_clear"], DEC_0, comp["leave_clear"], DEC_0))

        variance = to_dec(total_gross - total_prov_clear)
        if variance > DEC_0:
            jv_lines.append((exp_acc, f"فارق تصفية مخصصات موظف (زيادة): {emp['name']}", variance, DEC_0, variance, DEC_0))
        elif variance < DEC_0:
            surplus = abs(variance)
            jv_lines.append((exp_acc, f"عكس فائض مخصصات موظف (استقالة مبكرة): {emp['name']}", DEC_0, surplus, DEC_0, surplus))

        if adv_offset > DEC_0:
            settle_employee_advances_fifo(c, emp["id"], emp["name"], adv_offset)
            jv_lines.append((adv_acc, f"مقاصة سلف موظف عند التصفية: {emp['name']}", DEC_0, adv_offset, DEC_0, adv_offset))
        if net_cash > DEC_0:
            jv_lines.append((cash_acc, f"صرف صافي تصفية {stype}: {emp['name']}", DEC_0, net_cash, DEC_0, net_cash))

        tot_dr = sum((ln[2] for ln in jv_lines), DEC_0)
        jv_id, jv_no = generate_id("JVHRS"), f"JV-HRSET-{uuid.uuid4().hex[:6].upper()}"
        post_journal_entry_atomic(
            c, entry_id=jv_id, entry_no=jv_no, entry_date=settle_date,
            description=f"قيد تصفية مستحقات ({stype}) للموظف: {emp['name']}",
            debit_account_id=jv_lines[0][0], credit_account_id=jv_lines[-1][0],
            amount=tot_dr, base_amount=tot_dr, ref_type="HRSettlement", ref_id=emp["id"],
            currency=base_curr, exchange_rate=Decimal("1"), notes=clean_str(data.get("notes") or stype),
            created_by=uid, lines=jv_lines,
        )

        if comp["eosb_clear"] > DEC_0 or comp["gross_eosb"] > DEC_0:
            c.execute(
                "INSERT INTO public.hr_accrual_entries (id, period_key, employee_id, accrual_type, entry_kind, service_months, days_delta, amount_base, cost_center_id, journal_entry_id, payment_id, status, notes, created_by) "
                "VALUES (%s, %s, %s, 'EOSB', 'SETTLEMENT', 0, 0, %s, %s, %s, %s, 'POSTED', %s, %s);",
                (generate_id("HRS"), period_key, emp["id"], comp["gross_eosb"], cost_center_id, jv_id, pay_id, f"EOSB settlement ({stype})", uid),
            )
        if comp["leave_clear"] > DEC_0 or comp["gross_leave"] > DEC_0:
            c.execute(
                "INSERT INTO public.hr_accrual_entries (id, period_key, employee_id, accrual_type, entry_kind, service_months, days_delta, amount_base, cost_center_id, journal_entry_id, payment_id, status, notes, created_by) "
                "VALUES (%s, %s, %s, 'LEAVE', 'SETTLEMENT', 0, %s, %s, %s, %s, %s, 'POSTED', %s, %s);",
                (generate_id("HRS"), period_key, emp["id"], -comp["leave_days_clear"], comp["gross_leave"], cost_center_id, jv_id, pay_id, f"Leave settlement ({stype})", uid),
            )

        new_eosb = to_dec(to_dec(emp["eosb_accrued_balance"]) - comp["eosb_clear"])
        new_ldays = to_dec(to_dec(emp["leave_accrued_days"]) - comp["leave_days_clear"])
        new_lbal = to_dec(to_dec(emp["leave_accrued_balance"]) - comp["leave_clear"])
        new_status = "منتهي الخدمة" if comp["deactivate"] else emp["status"]
        c.execute(
            "UPDATE public.employees SET eosb_accrued_balance = %s, leave_accrued_days = %s, "
            "leave_accrued_balance = %s, status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (new_eosb, new_ldays, new_lbal, new_status, emp["id"]),
        )
        refresh_chart_balances_atomic(c)
        log_audit_event(
            "hr_accrual_entries", emp["id"], "SETTLE_BENEFITS", user_id=uid, document_no=jv_no,
            new_values={"settlement_type": stype, "gross": float(total_gross), "advance_offset": float(adv_offset), "net_cash": float(net_cash), "variance": float(variance)},
            details=f"Settled {stype} for {emp['name']}", cur=c,
        )
        return {
            "employee_id": emp["id"], "settlement_type": stype, "journal_entry_id": jv_id,
            "entry_no": jv_no, "payment_id": pay_id, "voucher_no": pay_no,
            "provision_cleared": float(total_prov_clear), "gross_entitlement": float(total_gross),
            "ias19_variance": float(variance), "advance_offset": float(adv_offset),
            "net_cash_paid": float(net_cash), "remaining_eosb": float(new_eosb),
            "remaining_leave_days": float(new_ldays), "remaining_leave_balance": float(new_lbal),
        }
