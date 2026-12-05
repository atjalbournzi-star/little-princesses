# tests/audit/sim/sim_month_and_faults.py
# Month-End Routines (Depreciation, Payroll FIFO, Asset Disposals) + 6%+ Intentional Fault Injection

import time
from decimal import Decimal
from psycopg2 import OperationalError, InterfaceError
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_purchase_return import return_purchase_items
from services.pg.pg_purchase_settlement import get_purchase_settlement_summary
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_orders_write import add_order
from services.pg.pg_expenses import add_expense
from services.pg.pg_payroll_runs import disburse_payroll_run_atomic
from services.pg.pg_warehouses import transfer_warehouse_stock
from services.pg.pg_fixed_assets import run_monthly_depreciation
from services.pg.pg_fixed_assets_disposal import dispose_fixed_asset
from tests.audit.sim.sim_ops import bump_stat, get_pur_remaining


def with_net_retry(fn, *args, retries=3, **kwargs):
    for attempt in range(1, retries + 1):
        try:
            return fn(*args, **kwargs)
        except (OperationalError, InterfaceError) as exc:
            if attempt >= retries:
                raise
            print(f"  [NET-RETRY {attempt}/{retries}] {type(exc).__name__} - recovering pool in 3s...", flush=True)
            time.sleep(3)
            try:
                with get_db_cursor(commit=False) as c:
                    c.execute("SELECT 1;")
            except Exception:
                pass


def run_month_end_routines(state, month_num):
    fx, fy = state["fx"], state["fy"]
    pk = f"{fy:04d}-{month_num:02d}"

    dep = with_net_retry(run_monthly_depreciation, {"period_key": pk, "user_id": fx["user_id"]})
    if dep.get("posted_count", 0) > 0:
        bump_stat(state, "monthly_depreciation")

    records, next_adv = [], {}
    for emp in state["employees"]:
        open_adv = state["emp_adv_open"].get(emp["id"], DEC_0)
        ded = min(open_adv, Decimal("1500.0000")) if open_adv > DEC_0 else DEC_0
        records.append({
            "empId": emp["id"], "name": emp["name"],
            "baseSalary": float(emp.get("salary") or 20000),
            "bonus": 500, "deductions": float(ded), "currency": fx["base_curr"],
        })
        next_adv[emp["id"]] = to_dec(open_adv - ded)
    with_net_retry(disburse_payroll_run_atomic, {"month": pk, "account_id": fx["bank_acc"], "records": records})
    state["emp_adv_open"].update(next_adv)
    bump_stat(state, "monthly_payroll")

    if month_num == 9:
        with_net_retry(dispose_fixed_asset, {
            "asset_id": state["fixed_assets"][1]["id"], "disposal_date": f"{fy:04d}-09-28",
            "sale_proceeds": Decimal("5000.0000"), "receiving_account_id": fx["bank_acc"],
            "notes": "بيع أصل بربح محاكاة", "user_id": fx["user_id"],
        })
        bump_stat(state, "asset_disposal_gain")
    elif month_num == 10:
        with_net_retry(dispose_fixed_asset, {
            "asset_id": state["fixed_assets"][2]["id"], "disposal_date": f"{fy:04d}-10-28",
            "sale_proceeds": Decimal("1000.0000"), "receiving_account_id": fx["cash_acc"],
            "notes": "بيع أصل بخسارة محاكاة", "user_id": fx["user_id"],
        })
        bump_stat(state, "asset_disposal_loss")

    # Clear month-local reversal/return pools before locking this period
    state["posted_expenses"].clear()
    state["treasury_vouchers"].clear()
    state["pos_sales"].clear()
    state["returnable_purchases"].clear()


def run_intentional_fault(state, dt, rng):
    """يحقن عملية خاطئة متعمدة (6%+) ويجب على النظام رفضها بنسبة 100%"""
    fx = state["fx"]
    choices = ["unbal_jv", "out_of_year", "header_post", "neg_expense", "pos_oversell", "over_transfer", "general_cust_partial_pos"]
    if state["locked_months"]:
        choices.append("locked_period")
    if state["credit_purchases"]:
        choices.append("overpay_supplier")
    if state["returnable_purchases"]:
        choices.append("over_return_pur")
    fault = rng.choice(choices)
    state["stats"]["faults_injected"] += 1

    try:
        if fault == "unbal_jv":
            add_journal_entry({"date": dt, "description": "FAULT unbalanced", "lines": [{"account_id": fx["cash_acc"], "debit": 1000, "credit": 0}, {"account_id": fx["rev_acc"], "debit": 0, "credit": 999.99}]})
        elif fault == "locked_period":
            lpk = rng.choice(state["locked_months"])
            add_journal_entry({"date": f"{lpk}-15", "description": "FAULT locked period", "lines": [{"account_id": fx["cash_acc"], "debit": 100, "credit": 0}, {"account_id": fx["rev_acc"], "debit": 0, "credit": 100}]})
        elif fault == "out_of_year":
            add_journal_entry({"date": "2023-05-10", "description": "FAULT out of year", "lines": [{"account_id": fx["cash_acc"], "debit": 100, "credit": 0}, {"account_id": fx["rev_acc"], "debit": 0, "credit": 100}]})
        elif fault == "header_post":
            add_journal_entry({"date": dt, "description": "FAULT header", "lines": [{"account_id": "ACC-1", "debit": 100, "credit": 0}, {"account_id": fx["rev_acc"], "debit": 0, "credit": 100}]})
        elif fault == "neg_expense":
            add_expense({"category": "كهرباء", "subtotal_amount": -500, "currency": fx["base_curr"], "date": dt, "source_account_id": fx["cash_acc"]})
        elif fault == "pos_oversell":
            add_order({"is_pos": True, "order_date": dt, "user_id": fx["user_id"], "items": [{"variant_id": state["variants"][0]["id"], "quantity": 9999, "unit_price": 5000}]})
        elif fault == "general_cust_partial_pos":
            v0 = state["variants"][0]
            add_order({"is_pos": True, "order_date": dt, "user_id": fx["user_id"], "split_payment_details": {"cash_amount": 100, "bank_amount": 0}, "items": [{"variant_id": v0["id"], "quantity": 1, "unit_price": v0.get("selling_price") or 8500}]})
        elif fault == "over_transfer":
            transfer_warehouse_stock({"inventory_id": state["items"][0]["id"], "from_warehouse_id": state["warehouses"][0]["id"], "to_warehouse_id": state["warehouses"][1]["id"], "quantity": Decimal("99999.0000"), "transfer_date": dt, "user_id": fx["user_id"]})
        elif fault == "overpay_supplier":
            rec = state["credit_purchases"][0]
            rem = get_pur_remaining(rec["id"])
            add_voucher({"voucher_type": "سند صرف", "amount": to_dec(rem + Decimal("500.0000")), "currency": fx["base_curr"], "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"], "invoice_id": rec["id"], "date": dt, "user_id": fx["user_id"]})
        elif fault == "over_return_pur":
            rec = state["returnable_purchases"][0]
            return_purchase_items({"purchase_id": rec["id"], "item_name": rec["item_name"], "qty": to_dec(rec["qty_rem"] + Decimal("50.0000")), "return_date": dt})
        raise AssertionError(f"CRITICAL FAILURE: Fault [{fault}] was NOT rejected by the system!")
    except AssertionError:
        raise
    except (OperationalError, InterfaceError):
        state["stats"]["faults_injected"] -= 1
        raise
    except Exception:
        state["stats"]["faults_rejected"] += 1
