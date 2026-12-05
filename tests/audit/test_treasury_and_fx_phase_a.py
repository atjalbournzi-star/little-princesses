# tests/audit/test_treasury_and_fx_phase_a.py
# Phase A Live Audit: Treasury Transfers, Negative Cash Guard (5 Paths), Multi-Currency & Realized FX (IAS 21)

import os
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from services.pg.db_pool import get_db_cursor, ensure_base_system_seed
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_accounts import add_account
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_expenses import add_expense, approve_expense_atomic
from services.pg.pg_advances import add_advance
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_purchase_settlement import get_purchase_settlement_summary
from services.pg.pg_reconciliations import get_reconciliations_pg
from services.pg.pg_financial_reports import get_trial_balance_pg, get_balance_sheet_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.security.period_lock import toggle_fiscal_period
from tests.audit.audit_helpers import snapshot_clean_state, restore_clean_state, assert_zero_pollution, get_live_fixtures
from tests.audit.sim.sim_verifier import _run_sql_reconciliations


def _acc_bal(acc_id):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COALESCE(current_balance, 0) AS b FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
        return to_dec((cur.fetchone() or {}).get("b"))


def _set_rate(code, rate):
    with get_db_cursor(commit=True) as cur:
        cur.execute("UPDATE public.currencies SET exchange_rate = %s WHERE code = %s;", (Decimal(str(rate)), code))


def _expect_blocked(fn, label):
    try:
        fn()
    except ValueError as exc:
        return True, f"blocked: {str(exc)[:75]}"
    return False, f"SECURITY FAILURE: {label} was NOT blocked!"


def main():
    t0 = time.monotonic()
    ensure_base_system_seed()
    snap = snapshot_clean_state()
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT code, exchange_rate FROM public.currencies;")
        orig_rates = {r["code"]: r["exchange_rate"] for r in cur.fetchall()}

    checks = []
    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)
            cur.execute("SELECT id FROM public.users WHERE is_active = TRUE AND LOWER(role) IN ('admin', 'accountant') AND id <> %s LIMIT 1;", (fx["user_id"],))
            r_app = cur.fetchone()
            approver_id = r_app["id"] if r_app else fx["user_id"]
            cur.execute("SELECT id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh_id = cur.fetchone()["id"]

        toggle_fiscal_period("2026-06", is_locked=False, user_id=fx["user_id"], notes="Phase A Audit")
        cap = add_account({
            "code": f"{fx['equity_parent_code']}.97", "name": "رأس مال اختبار الخزينة والعملات",
            "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
            "normal_balance": "Credit", "is_group": False, "is_postable": True,
        })
        add_journal_entry({
            "date": "2026-06-01", "ref_type": "Opening", "ref_id": "OPEN-PHASE-A",
            "description": "قيد افتتاحي لاختبار الخزينة والعملات",
            "lines": [
                {"account_id": "ACC-101-1", "debit": 50000, "credit": 0},
                {"account_id": "ACC-101-3", "debit": 200000, "credit": 0},
                {"account_id": "ACC-102-1", "debit": 200000, "credit": 0},
                {"account_id": cap["id"], "debit": 0, "credit": 450000},
            ],
        })

        # 1. Internal Transfer: Cash (ACC-101-1) -> Bank (ACC-102-1)
        add_voucher({
            "voucher_type": "سند قبض", "amount": 15000, "currency": "YER", "date": "2026-06-02",
            "account_id": "ACC-102-1", "target_account_id": "ACC-101-1",
            "party_name": "تحويل داخلي من الصندوق للبنك", "user_id": fx["user_id"],
        })
        c_bal, b_bal = _acc_bal("ACC-101-1"), _acc_bal("ACC-102-1")
        rec = get_reconciliations_pg()
        checks.append(("T1_INTERNAL_TRANSFER", c_bal == Decimal("35000.0000") and b_bal == Decimal("215000.0000") and rec["is_balanced"], f"Cash={c_bal}, Bank={b_bal}, recon_diff={rec['total_diff']}"))

        # 2. Negative Cash Guard across 5 Outflow Paths (Cash available = 35,000; try 40,000)
        exp_draft = add_expense({"category": "كهرباء ومياه", "subtotal_amount": 40000, "currency": "YER", "date": "2026-06-03", "status": "draft", "source_account_id": "ACC-101-1", "user_id": fx["user_id"]})
        ok2a, d2a = _expect_blocked(lambda: approve_expense_atomic({"id": exp_draft["id"], "user_id": approver_id}), "Expense>Cash")
        ok2b, d2b = _expect_blocked(lambda: add_voucher({"voucher_type": "سند صرف", "amount": 40000, "currency": "YER", "date": "2026-06-03", "account_id": "ACC-101-1", "party_name": "مورد اختبار", "user_id": fx["user_id"]}), "Voucher>Cash")
        ok2c, d2c = _expect_blocked(lambda: add_voucher({"voucher_type": "سند قبض", "amount": 40000, "currency": "YER", "date": "2026-06-03", "account_id": "ACC-102-1", "target_account_id": "ACC-101-1", "party_name": "تحويل فوق الرصيد", "user_id": fx["user_id"]}), "Transfer>Cash")
        ok2d, d2d = _expect_blocked(lambda: add_advance({"emp_name": "موظف اختبار سالب", "amount": 40000, "currency": "YER", "account_id": "ACC-101-1", "advance_date": "2026-06-03", "user_id": fx["user_id"]}), "Advance>Cash")
        ok2e, d2e = _expect_blocked(lambda: add_purchase({"supplier_name": "مورد نقدي اختبار", "invoice_date": "2026-06-03", "currency": "YER", "payment_method": "نقد (كاش)", "account_id": "ACC-101-1", "warehouse_id": wh_id, "user_id": fx["user_id"], "items": [{"item_name": "حرير اختبار سالب", "qty": 10, "cost": 4000}]}), "CashPur>Cash")
        c_after_blk = _acc_bal("ACC-101-1")
        checks.append(("T2_NEG_CASH_EXPENSE", ok2a, d2a))
        checks.append(("T2_NEG_CASH_VOUCHER", ok2b, d2b))
        checks.append(("T2_NEG_CASH_TRANSFER", ok2c, d2c))
        checks.append(("T2_NEG_CASH_ADVANCE", ok2d, d2d))
        checks.append(("T2_NEG_CASH_PURCHASE", ok2e and c_after_blk == Decimal("35000.0000"), f"{d2e} | Cash_unchanged={c_after_blk}"))

        # 3. Multi-Currency USD (530 -> 540): Full Settlement & Realized FX LOSS (1,000 YER -> ACC-506)
        _set_rate("USD", "530.0000")
        p1 = add_purchase({
            "supplier_name": "مورد دولار خسارة صرف", "invoice_date": "2026-06-05", "currency": "USD",
            "payment_method": "آجل", "warehouse_id": wh_id, "user_id": fx["user_id"],
            "items": [{"item_name": "تفته تركي دولار 1", "unit": "متر", "qty": 10, "cost": 10}],
        })
        _set_rate("USD", "540.0000")
        v1 = add_voucher({
            "voucher_type": "سند صرف", "amount": 100, "currency": "USD", "date": "2026-06-10",
            "payment_method": "نقد (كاش)", "account_id": "ACC-101-3", "invoice_id": p1["id"], "user_id": fx["user_id"],
        })
        with get_db_cursor(commit=False) as cur:
            s1 = get_purchase_settlement_summary(cur, p1["id"])
        fx_loss_bal, ap_bal1 = _acc_bal("ACC-506"), _acc_bal("ACC-201")
        checks.append(("T3_FX_USD_LOSS_530_540", v1.get("invoice_payment_status") == "Paid" and s1["remaining_orig"] == DEC_0 and fx_loss_bal == Decimal("1000.0000") and ap_bal1 == DEC_0, f"status={v1.get('invoice_payment_status')}, rem_usd={s1['remaining_orig']}, ACC-506={fx_loss_bal}, AP={ap_bal1}"))

        # 4. Multi-Currency USD (530 -> 520): Partial + Overpay Guard + Final Settlement & Realized FX GAIN (1,000 YER -> ACC-402)
        _set_rate("USD", "530.0000")
        p2 = add_purchase({
            "supplier_name": "مورد دولار ربح صرف", "invoice_date": "2026-06-12", "currency": "USD",
            "payment_method": "آجل", "warehouse_id": wh_id, "user_id": fx["user_id"],
            "items": [{"item_name": "حرير أليسا دولار 2", "unit": "متر", "qty": 10, "cost": 10}],
        })
        _set_rate("USD", "520.0000")
        v2a = add_voucher({"voucher_type": "سند صرف", "amount": 40, "currency": "USD", "date": "2026-06-15", "payment_method": "نقد (كاش)", "account_id": "ACC-101-3", "invoice_id": p2["id"], "user_id": fx["user_id"]})
        ok_ov, d_ov = _expect_blocked(lambda: add_voucher({"voucher_type": "سند صرف", "amount": 65, "currency": "USD", "date": "2026-06-16", "payment_method": "نقد (كاش)", "account_id": "ACC-101-3", "invoice_id": p2["id"], "user_id": fx["user_id"]}), "FX_Overpay")
        v2b = add_voucher({"voucher_type": "سند صرف", "amount": 60, "currency": "USD", "date": "2026-06-18", "payment_method": "نقد (كاش)", "account_id": "ACC-101-3", "invoice_id": p2["id"], "user_id": fx["user_id"]})
        with get_db_cursor(commit=False) as cur:
            s2 = get_purchase_settlement_summary(cur, p2["id"])
        fx_gain_bal, ap_bal2 = _acc_bal("ACC-402"), _acc_bal("ACC-201")
        checks.append(("T4_FX_USD_OVERPAY_GUARD", ok_ov and v2a.get("invoice_payment_status") == "Partial", f"{d_ov} | after_40USD={v2a.get('invoice_payment_status')}"))
        checks.append(("T4_FX_USD_GAIN_530_520", v2b.get("invoice_payment_status") == "Paid" and s2["remaining_orig"] == DEC_0 and fx_gain_bal == Decimal("1000.0000") and ap_bal2 == DEC_0, f"status={v2b.get('invoice_payment_status')}, rem_usd={s2['remaining_orig']}, ACC-402={fx_gain_bal}, AP={ap_bal2}"))

        # 5. Global Financial Integrity (TB, BS, CF IAS 7, Radar 5-Eq, SQL Q1..Q10)
        tb = get_trial_balance_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        bs = get_balance_sheet_pg({"end_date": "2026-06-30"})
        cf = get_cash_flow_statement_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        radar = check_accounting_integrity()
        recons = _run_sql_reconciliations()
        checks.append(("T5_TB_BS_CF_ZERO_DIFF", tb["is_balanced"] and tb["diff"] == 0.0 and bs["isBalanced"] and bs["diff"] == 0.0 and cf["isReconciled"] and cf["diff"] == 0.0, f"TB={tb['diff']}, BS={bs['diff']}, CF={cf['diff']}"))
        checks.append(("T5_INTEGRITY_RADAR", radar["overall_status"] == "HEALTHY", f"status={radar['overall_status']} | " + ", ".join(f"{e['id']}={e['diff']}" for e in radar["equations"])))
        bad_q = [(c, d) for c, d, _ in recons if d > (Decimal("0.05") if c == "Q5_INVENTORY_VAL" else DEC_0)]
        checks.append(("T5_SQL_Q1_TO_Q10", len(bad_q) == 0, "ALL 10 QUERIES ZERO DIFF" if not bad_q else f"FAILED: {bad_q}"))
    finally:
        for code, rate in orig_rates.items():
            _set_rate(code, rate)
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "Phase-A Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))

    failed = sum(1 for _, ok, _ in checks if not ok)
    print("==========================================================================")
    print(" PHASE A AUDIT REPORT: TREASURY, NEGATIVE CASH GUARD & REALIZED FX (IAS 21)")
    print("==========================================================================")
    for name, ok, det in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:26s} | {det}")
    verdict = "PASS" if failed == 0 and len(checks) > 0 else "FAIL"
    print("")
    print(f"=== FINAL VERDICT: {verdict} | CHECKS={len(checks)-failed}/{len(checks)} | ELAPSED={time.monotonic()-t0:.1f}s | ZERO_POLLUTION=True ===")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()