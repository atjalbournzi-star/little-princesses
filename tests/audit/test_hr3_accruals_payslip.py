# tests/audit/test_hr3_accruals_payslip.py
# Wave 39 Permanent Audit Check #59 (HR3 / IAS 19): EOSB & Leave Accruals, Settlement + Advance Offset,
# Immutable Payslip Lock (payroll_items SQL Guard + SHA-256) & Trial Balance Parity (<= 200 LOC, ZERO_POLLUTION=True)

import json
from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_audit_chain import verify_audit_chain_integrity
from services.pg.pg_delivery_cogs import refresh_chart_balances_atomic
from services.pg.pg_hr_accruals_engine import run_monthly_hr_accruals
from services.pg.pg_hr_payslip_queries import (
    build_payslip_snapshot_and_hash, get_employee_provision_balances, get_locked_payslip,
)
from services.pg.pg_hr_settlement import settle_employee_benefits

_PERIOD = "2031-06"
_EMP_A = "EMP-HR3-AUDIT-A"
_EMP_B = "EMP-HR3-AUDIT-B"


def _bal(cur, acc_id: str) -> Decimal:
    cur.execute("SELECT COALESCE(current_balance, 0) AS b FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return Decimal(str(cur.fetchone()["b"])).quantize(Decimal("0.0001"))


def _seed_rollback_fixtures(cur):
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND account_code LIKE '101%' ORDER BY account_code ASC LIMIT 1;")
    cash_acc = cur.fetchone()["id"]
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND account_code LIKE '3%' ORDER BY account_code ASC LIMIT 1;")
    eq_acc = cur.fetchone()["id"]
    cur.execute("SELECT id FROM public.users ORDER BY id ASC LIMIT 1;")
    urow = cur.fetchone()
    uid = urow["id"] if urow else None

    cur.execute(
        "INSERT INTO public.fiscal_periods (period_key, start_date, end_date, is_locked, notes, tenant_id) "
        "VALUES (%s, '2031-06-01', '2031-06-30', FALSE, 'HR3 rollback-only period', COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01')) "
        "ON CONFLICT DO NOTHING;",
        (_PERIOD,),
    )
    amt, zero = Decimal("50000.0000"), Decimal("0")
    post_journal_entry_atomic(
        cur, entry_id="JV-HR3-FUND", entry_no="JV-HR3-FUND", entry_date="2031-06-01",
        description="HR3 rollback-only treasury seed", debit_account_id=cash_acc, credit_account_id=eq_acc,
        amount=amt, base_amount=amt, ref_type="OpeningBalance", ref_id="HR3-FUND",
        currency="YER", exchange_rate=Decimal("1"), notes="HR3 CI cash seed", created_by=uid,
        lines=[(cash_acc, "HR3 Cash Dr", amt, zero, amt, zero), (eq_acc, "HR3 Equity Cr", zero, amt, zero, amt)],
    )
    # Seed 2 employees: Emp A (<5y -> 0.5x/12 => EOSB 1000, Leave 2.5d=2000); Emp B (>5y -> 1.0x/12 => EOSB 1000, Leave 2.5d=1000)
    cur.execute(
        "INSERT INTO public.employees (id, name, full_name, role, salary, currency, hire_date, status, annual_leave_days) "
        "VALUES (%s, 'HR3 Emp A', 'HR3 Emp A', 'خياط', 24000, 'YER', '2029-01-01', 'نشط', 30.00), "
        "       (%s, 'HR3 Emp B', 'HR3 Emp B', 'مصممة', 12000, 'YER', '2025-01-01', 'نشط', 30.00);",
        (_EMP_A, _EMP_B),
    )
    # Seed open advance (400 YER) on Emp A (ACC-107 Dr / Cash Cr)
    adv_amt = Decimal("400.0000")
    cur.execute(
        "INSERT INTO public.employee_advances (id, employee_id, employee_name, amount, remaining_amount, currency, advance_date, status) "
        "VALUES ('ADV-HR3-01', %s, 'HR3 Emp A', 400.0000, 400.0000, 'YER', '2031-06-05', 'active');",
        (_EMP_A,),
    )
    post_journal_entry_atomic(
        cur, entry_id="JV-HR3-ADV", entry_no="JV-HR3-ADV", entry_date="2031-06-05",
        description="HR3 rollback-only advance seed", debit_account_id="ACC-107", credit_account_id=cash_acc,
        amount=adv_amt, base_amount=adv_amt, ref_type="Advance", ref_id="ADV-HR3-01",
        currency="YER", exchange_rate=Decimal("1"), notes="HR3 advance", created_by=uid,
        lines=[("ACC-107", "Advance Dr", adv_amt, zero, adv_amt, zero), (cash_acc, "Cash Cr", zero, adv_amt, zero, adv_amt)],
    )
    refresh_chart_balances_atomic(cur)
    return cash_acc, uid


def run_hr3_eosb_leave_accruals_and_payslip_immutability():
    """Verifies IAS 19 monthly accruals, duplicate block, settlement+variance+advance offset & payroll_items SQL lock."""
    with get_db_cursor(commit=False) as cur:
        pre_chain = verify_audit_chain_integrity(cur=cur)
        assert pre_chain["valid"], f"Pre-flight audit chain invalid: {pre_chain}"
        pre_total = int(pre_chain["total_count"])
        cur.execute("SELECT last_value, is_called FROM public.audit_logs_id_seq;")
        pre_seq = dict(cur.fetchone())

    try:
        with get_db_cursor(commit=False) as cur:
            cash_acc, uid = _seed_rollback_fixtures(cur)
            base_eosb, base_leave, base_exp = _bal(cur, "ACC-205"), _bal(cur, "ACC-206"), _bal(cur, "ACC-511")

            # 1. Run monthly IAS 19 accruals for Emp A and Emp B separately/scoped
            r_a = run_monthly_hr_accruals({"period_key": _PERIOD, "employee_id": _EMP_A}, actor=uid, cur=cur)
            r_b = run_monthly_hr_accruals({"period_key": _PERIOD, "employee_id": _EMP_B}, actor=uid, cur=cur)
            assert r_a["total_eosb_base"] == 1000.0 and r_a["total_leave_base"] == 2000.0, f"Bad Emp A accrual: {r_a}"
            assert r_b["total_eosb_base"] == 1000.0 and r_b["total_leave_base"] == 1000.0, f"Bad Emp B accrual: {r_b}"
            assert _bal(cur, "ACC-205") - base_eosb == Decimal("2000.0000")
            assert _bal(cur, "ACC-206") - base_leave == Decimal("3000.0000")
            assert _bal(cur, "ACC-511") - base_exp == Decimal("5000.0000")

            # 2. Duplicate accrual for same employee/period MUST be blocked
            dup_blocked = False
            cur.execute("SAVEPOINT sp_dup;")
            try:
                run_monthly_hr_accruals({"period_key": _PERIOD, "employee_id": _EMP_A}, actor=uid, cur=cur)
            except ValueError as exc:
                dup_blocked = "DUPLICATE_ACCRUAL_PERIOD" in str(exc)
                cur.execute("ROLLBACK TO SAVEPOINT sp_dup;")
            assert dup_blocked, "Duplicate monthly IAS 19 accrual was not blocked!"

            # 3. Direct SQL UPDATE/DELETE on hr_accrual_entries MUST be blocked by immutability trigger
            entry_id = r_a["entries"][0]["id"]
            acc_upd_blk = acc_del_blk = False
            cur.execute("SAVEPOINT sp_hru;")
            try:
                cur.execute("UPDATE public.hr_accrual_entries SET amount_base = 1 WHERE id = %s;", (entry_id,))
            except psycopg2.Error:
                acc_upd_blk = True
                cur.execute("ROLLBACK TO SAVEPOINT sp_hru;")
            cur.execute("SAVEPOINT sp_hrd;")
            try:
                cur.execute("DELETE FROM public.hr_accrual_entries WHERE id = %s;", (entry_id,))
            except psycopg2.Error:
                acc_del_blk = True
                cur.execute("ROLLBACK TO SAVEPOINT sp_hrd;")
            assert acc_upd_blk and acc_del_blk, "hr_accrual_entries SQL immutability guard failed!"

            # 4. Early-resignation EOSB_FINAL settlement on Emp A (eosb_entitlement=800 vs 1000 -> -200 surplus, +2000 leave - 400 FIFO advance = 2400 net cash)
            st = settle_employee_benefits(
                {"employee_id": _EMP_A, "settlement_type": "EOSB_FINAL", "date": "2031-06-30", "eosb_entitlement": "800.0000", "cash_account_id": cash_acc},
                actor=uid, cur=cur,
            )
            assert st["gross_entitlement"] == 2800.0 and st["ias19_variance"] == -200.0
            assert st["advance_offset"] == 400.0 and st["net_cash_paid"] == 2400.0
            assert st["remaining_eosb"] == 0.0 and st["remaining_leave_days"] == 0.0
            assert _bal(cur, "ACC-205") - base_eosb == Decimal("1000.0000")
            assert _bal(cur, "ACC-206") - base_leave == Decimal("1000.0000")
            assert _bal(cur, "ACC-511") - base_exp == Decimal("4800.0000")

            # Negative leave encashment blocked on Emp B (only 2.50 days accrued)
            neg_leave_blk = False
            cur.execute("SAVEPOINT sp_negl;")
            try:
                settle_employee_benefits({"employee_id": _EMP_B, "settlement_type": "LEAVE_ENCASHMENT", "date": "2031-06-30", "leave_days": "10.00", "cash_account_id": cash_acc}, actor=uid, cur=cur)
            except ValueError as exc:
                neg_leave_blk = "NEGATIVE_LEAVE_BLOCKED" in str(exc)
                cur.execute("ROLLBACK TO SAVEPOINT sp_negl;")
            assert neg_leave_blk, "Over-encashment causing negative leave balance was not blocked!"

            # 5. Locked Payslip Snapshot + SHA-256 verification + direct SQL UPDATE/DELETE block on payroll_items
            cur.execute(
                "INSERT INTO public.payroll_runs (id, run_no, month, run_date, status, total_gross, total_deductions, total_net, currency, disbursed_at) "
                "VALUES ('PRUN-HR3-01', 'RUN-HR3-01', %s, '2031-06-30', 'تم الصرف', 12000, 0, 12000, 'YER', CURRENT_TIMESTAMP);",
                (_PERIOD,),
            )
            snap, digest = build_payslip_snapshot_and_hash(
                item_id="PITEM-HR3-01", payroll_run_id="PRUN-HR3-01", month=_PERIOD,
                employee_id=_EMP_B, employee_name="HR3 Emp B", base_amount=Decimal("12000"),
                piece_rate_total=DEC_0, incentives=DEC_0, deductions=DEC_0,
                advances_recovered=DEC_0, net_payable=Decimal("12000"), currency="YER",
            )
            cur.execute(
                "INSERT INTO public.payroll_items (id, payroll_run_id, employee_id, base_amount, piece_rate_total, incentives, deductions, advances_recovered, net_payable, payment_status, payslip_hash, payslip_snapshot) "
                "VALUES ('PITEM-HR3-01', 'PRUN-HR3-01', %s, 12000, 0, 0, 0, 0, 12000, 'تم الصرف', %s, %s::jsonb);",
                (_EMP_B, digest, json.dumps(snap, ensure_ascii=False)),
            )
            ps = get_locked_payslip("PITEM-HR3-01", cur=cur)
            assert ps["integrity_valid"] is True and ps["payslip_hash"] == digest

            pi_upd_blk = pi_del_blk = False
            cur.execute("SAVEPOINT sp_piu;")
            try:
                cur.execute("UPDATE public.payroll_items SET net_payable = 99999 WHERE id = 'PITEM-HR3-01';")
            except psycopg2.Error:
                pi_upd_blk = True
                cur.execute("ROLLBACK TO SAVEPOINT sp_piu;")
            cur.execute("SAVEPOINT sp_pid;")
            try:
                cur.execute("DELETE FROM public.payroll_items WHERE id = 'PITEM-HR3-01';")
            except psycopg2.Error:
                pi_del_blk = True
                cur.execute("ROLLBACK TO SAVEPOINT sp_pid;")
            assert pi_upd_blk and pi_del_blk, "payroll_items SQL immutability trigger failed!"

            # 6. Verify GL Trial Balance parity (SUM debit_base == SUM credit_base) & balances query
            cur.execute("SELECT COALESCE(SUM(debit_base - credit_base), 0) AS tb_diff FROM public.journal_entry_lines;")
            assert Decimal(str(cur.fetchone()["tb_diff"])) == Decimal("0"), "Trial Balance out of balance after HR3!"
            bal_view = get_employee_provision_balances({"employee_id": _EMP_B}, cur=cur)
            assert bal_view["summary"]["total_eosb_provision"] == 1000.0 and bal_view["summary"]["total_leave_provision"] == 1000.0
            cur.connection.rollback()
    finally:
        with get_db_cursor(commit=True, system_bypass=True) as cl:
            cl.execute("SELECT setval('public.audit_logs_id_seq', %s, %s);", (pre_seq["last_value"], pre_seq["is_called"]))
        final_chain = verify_audit_chain_integrity()
        assert final_chain["valid"] and final_chain["total_count"] == pre_total, f"Zero-pollution drift: {final_chain}"

    return "IAS19_Accruals(<5y+>=5y)+DupBlocked+AccrualSQLImmut+Settlement(Surplus+FIFOAdv)+NegLeaveBlocked+PayslipSHA256+PayrollItemSQLGuard+TB=0+ZERO_POLLUTION=True"
