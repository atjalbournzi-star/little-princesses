# tests/audit/test_hr_expenses_and_vouchers.py
# E1: Operating Expense Draft->Post, Immutability (App+SQL), IFRS Expense Reversal, and Treasury Voucher Lifecycle + Guards
# E2: Employee Advances (ACC-107), SQL Advance/Employee Guards, Over-Deduction Block, Compound Payroll Run + FIFO, and Double-Pay Block

import datetime
from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_expenses import add_expense, approve_expense_atomic, delete_expense
from services.pg.pg_expenses_post import reverse_expense_atomic
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_vouchers_reverse import reverse_voucher
from services.pg.pg_employees import add_employee, delete_employee
from services.pg.pg_advances import add_advance
from services.pg.pg_payroll_runs import disburse_payroll_run_atomic
from services.pg.pg_payroll_post import post_payroll
from services.pg.account_resolver import resolve_labor_expense_account, resolve_account_id
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures, existing_operational_tables


def _clean_ops():
    with get_db_cursor(commit=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")


def _bal(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return Decimal(str(cur.fetchone()["current_balance"]))


def _seed_treasury(fx, dt, ref_id, amt=50000):
    add_journal_entry({"date": dt, "ref_type": "Opening", "ref_id": ref_id, "description": f"تمويل خزينة {ref_id}", "lines": [{"account_id": fx["cash_acc"], "debit": amt, "credit": 0}, {"account_id": fx["bank_acc"], "debit": amt, "credit": 0}, {"account_id": "ACC-302", "debit": 0, "credit": amt * 2}]})


def run_e1_expenses_vouchers_and_reversals():
    _clean_ops()
    today = datetime.date.today().isoformat()
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    _seed_treasury(fx, today, "OPEN-E1")
    # 1. Draft expense: subtotal=5000, discount=500, tax=225 -> net=4725.0000
    exp = add_expense({
        "category": "كهرباء ومياه", "subtotal_amount": 5000, "discount_amount": 500, "tax_amount": 225,
        "currency": fx["base_curr"], "date": today, "status": "draft",
        "source_account_id": fx["cash_acc"], "user_id": fx["user_id"], "notes": "فاتورة كهرباء المعمل",
    })
    exp_id = exp["id"]
    assert exp["status"] == "draft" and Decimal(str(exp["net_amount"])) == Decimal("4725.0000")

    app_res = approve_expense_atomic({"id": exp_id, "user_id": fx["user_id"]})
    assert app_res["success"] is True and app_res["status"] == "posted"
    exp_acc = app_res["account_id"]

    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, exp_acc) == Decimal("4725.0000") and _bal(cur, fx["cash_acc"]) == Decimal("45275.0000")

    # 2. Posted Expense Immutability (App overwrite + App delete + SQL UPDATE + SQL DELETE)
    app_upd_blk = app_del_blk = sql_upd_blk = sql_del_blk = False
    try:
        add_expense({"id": exp_id, "category": "تلاعب", "subtotal_amount": 1, "date": today, "status": "posted"})
    except ValueError:
        app_upd_blk = True
    try:
        delete_expense({"id": exp_id})
    except ValueError:
        app_del_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.expenses SET amount = 1 WHERE id = %s;", (exp_id,))
    except psycopg2.Error:
        sql_upd_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.expenses WHERE id = %s;", (exp_id,))
    except psycopg2.Error:
        sql_del_blk = True
    assert app_upd_blk and app_del_blk and sql_upd_blk and sql_del_blk

    # 3. IFRS Expense Reversal -> restores Expense=0, Cash=0, blocks double-reversal
    rev_e = reverse_expense_atomic({"id": exp_id, "reason": "تصحيح قيد مصروف", "user_id": fx["user_id"]})
    assert rev_e["success"] is True and rev_e["status"] == "reversed"
    dup_exp_rev_blk = False
    try:
        reverse_expense_atomic({"id": exp_id, "reason": "تكرار"})
    except ValueError:
        dup_exp_rev_blk = True
    with get_db_cursor(commit=False) as cur:
        assert dup_exp_rev_blk and _bal(cur, exp_acc) == Decimal("0.0000") and _bal(cur, fx["cash_acc"]) == Decimal("50000.0000")

    # 4. Treasury Voucher (Bank -> Cash 8000) + Immutability (App+SQL) + Reversal
    vch = add_voucher({
        "voucher_type": "سند قبض", "amount": 8000, "currency": fx["base_curr"], "date": today,
        "account_id": fx["cash_acc"], "target_account_id": fx["bank_acc"], "party_name": "تحويل خزينة", "user_id": fx["user_id"],
    })
    v_id = vch["id"]
    v_app_blk = v_sql_upd_blk = v_sql_del_blk = False
    try:
        add_voucher({"id": v_id, "voucher_type": "سند قبض", "amount": 1, "date": today})
    except ValueError:
        v_app_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.payments SET amount = 1 WHERE id = %s;", (v_id,))
    except psycopg2.Error:
        v_sql_upd_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.payments WHERE id = %s;", (v_id,))
    except psycopg2.Error:
        v_sql_del_blk = True
    assert v_app_blk and v_sql_upd_blk and v_sql_del_blk

    rev_v = reverse_voucher({"id": v_id, "reason": "عكس تحويل خزينة", "user_id": fx["user_id"]})
    dup_v = reverse_voucher({"id": v_id, "reason": "تكرار"})
    assert rev_v["success"] is True and dup_v["success"] is False
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, fx["cash_acc"]) == Decimal("50000.0000") and _bal(cur, fx["bank_acc"]) == Decimal("50000.0000")
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "exp(5k-500+225=4725)+lock+rev=0, vch(8k)+lock+rev=0, radar=HEALTHY"


def run_e2_advances_payroll_fifo_and_guards():
    _clean_ops()
    today = datetime.date.today().isoformat()
    month = today[:7]
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        sal_exp_acc = resolve_labor_expense_account(cur, "ACC-501")
        adv_acc = resolve_account_id(cur, "ACC-107", "ACC-107")

    _seed_treasury(fx, today, "OPEN-E2")
    emp = add_employee({"name": "منى المصممة", "role": "مصممة أزياء", "type": "راتب شهري", "salary": 30000, "currency": fx["base_curr"]})
    emp_id = emp["id"]
    a1 = add_advance({"emp_id": emp_id, "emp_name": "منى المصممة", "amount": 4000, "currency": fx["base_curr"], "account_id": fx["cash_acc"], "advance_date": today, "month": month})
    a2 = add_advance({"emp_id": emp_id, "emp_name": "منى المصممة", "amount": 3000, "currency": fx["base_curr"], "account_id": fx["cash_acc"], "advance_date": today, "month": month})
    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, adv_acc) == Decimal("7000.0000") and _bal(cur, fx["cash_acc"]) == Decimal("43000.0000")

    adv_del_blk = adv_inc_blk = emp_del_blk = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.employee_advances WHERE id = %s;", (a1["advance_id"],))
    except psycopg2.Error:
        adv_del_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.employee_advances SET remaining_amount = 9999 WHERE id = %s;", (a1["advance_id"],))
    except psycopg2.Error:
        adv_inc_blk = True
    try:
        delete_employee({"id": emp_id})
    except (ValueError, psycopg2.Error):
        emp_del_blk = True
    assert adv_del_blk and adv_inc_blk and emp_del_blk

    over_ded_blk = False
    try:
        disburse_payroll_run_atomic({
            "month": month, "account_id": fx["cash_acc"],
            "records": [{"empId": emp_id, "name": "منى المصممة", "baseSalary": 30000, "bonus": 2000, "deductions": 8000, "currency": fx["base_curr"]}],
        })
    except ValueError:
        over_ded_blk = True
    assert over_ded_blk, "Payroll over-deduction beyond open advances was not blocked!"

    run_res = disburse_payroll_run_atomic({
        "month": month, "account_id": fx["cash_acc"],
        "records": [{"empId": emp_id, "name": "منى المصممة", "baseSalary": 30000, "bonus": 2000, "deductions": 5000, "currency": fx["base_curr"]}],
    })
    assert run_res["success"] is True and Decimal(str(run_res["total_net"])) == Decimal("27000.0000")
    pr_id, run_id = run_res["processed_records"][0]["id"], run_res["run_id"]

    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, sal_exp_acc) == Decimal("32000.0000") and _bal(cur, adv_acc) == Decimal("2000.0000")
        assert _bal(cur, fx["cash_acc"]) == Decimal("16000.0000")
        cur.execute("SELECT id, remaining_amount, status FROM public.employee_advances WHERE employee_id = %s ORDER BY created_at ASC;", (emp_id,))
        advs = cur.fetchall()
        assert Decimal(str(advs[0]["remaining_amount"])) == Decimal("0.0000") and advs[0]["status"] == "settled"
        assert Decimal(str(advs[1]["remaining_amount"])) == Decimal("2000.0000") and advs[1]["status"] == "active"

    dup_pay_blk = pr_upd_blk = pr_del_blk = run_del_blk = False
    try:
        post_payroll({"month": month, "account_id": fx["cash_acc"], "records": [{"empId": emp_id, "name": "منى المصممة", "baseSalary": 30000}]})
    except ValueError:
        dup_pay_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.payroll SET basic_salary = 1 WHERE id = %s;", (pr_id,))
    except psycopg2.Error:
        pr_upd_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.payroll WHERE id = %s;", (pr_id,))
    except psycopg2.Error:
        pr_del_blk = True
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM public.payroll_runs WHERE id = %s;", (run_id,))
    except psycopg2.Error:
        run_del_blk = True
    assert dup_pay_blk and pr_upd_blk and pr_del_blk and run_del_blk

    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "adv(4k+3k)->fifo_ded(5k,rem=2k)->payroll(32k,net27k)+double_pay_and_sql_locks=OK, radar=HEALTHY"
