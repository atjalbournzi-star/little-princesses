# tests/audit/test_cheques_and_bank_recon_phase_b.py
# Phase B Live Audit: Cheques Full Lifecycle (Received -> Deposited -> Cleared / Bounced) + Bank Reconciliation & Fees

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
from services.pg.pg_cheques import receive_cheque_atomic, deposit_cheque_atomic, clear_cheque_atomic, bounce_cheque_atomic
from services.pg.pg_bank_reconciliation import import_bank_statement_atomic, reconcile_bank_statement_atomic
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


def _cust_bal(cid):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COALESCE(current_balance, 0) AS b FROM public.customers WHERE id = %s;", (cid,))
        return to_dec((cur.fetchone() or {}).get("b"))


def _expect_err(fn, label):
    try:
        fn()
    except Exception as exc:
        return True, f"blocked: {str(exc)[:75]}"
    return False, f"GUARD FAILURE: {label} was NOT blocked!"


def main():
    t0 = time.monotonic()
    ensure_base_system_seed()
    snap = snapshot_clean_state()
    checks = []
    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)
        toggle_fiscal_period("2026-06", is_locked=False, user_id=fx["user_id"], notes="Phase B Audit")
        cap = add_account({
            "code": f"{fx['equity_parent_code']}.96", "name": "رأس مال اختبار الشيكات والتسوية",
            "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
            "normal_balance": "Credit", "is_group": False, "is_postable": True,
        })
        with get_db_cursor(commit=True) as cur:
            cur.execute("INSERT INTO public.customers (id, name, phone, current_balance) VALUES ('CHQ-C1', 'عميلة شيك محصل', '773000001', 18000.0000), ('CHQ-C2', 'عميلة شيك مرتد', '773000002', 12000.0000);")

        add_journal_entry({
            "date": "2026-06-01", "ref_type": "Opening", "ref_id": "OPEN-PHASE-B",
            "description": "قيد افتتاحي لاختبار دورة الشيكات والتسوية البنكية",
            "lines": [
                {"account_id": "ACC-101-1", "debit": 50000, "credit": 0},
                {"account_id": "ACC-102-1", "debit": 100000, "credit": 0},
                {"account_id": "ACC-104", "debit": 30000, "credit": 0},
                {"account_id": cap["id"], "debit": 0, "credit": 180000},
            ],
        })

        # T1: Cheque #1 Lifecycle (Received -> Deposited -> Cleared)
        c1 = receive_cheque_atomic({"cheque_number": "CHK-88001", "customer_id": "CHQ-C1", "bank_name": "بنك اليمن والكويت", "amount": 18000, "issue_date": "2026-06-05", "due_date": "2026-06-10", "user_id": fx["user_id"]})
        ok1a = _acc_bal("ACC-103-1") == Decimal("18000.0000") and _acc_bal("ACC-104") == Decimal("12000.0000") and _cust_bal("CHQ-C1") == DEC_0
        checks.append(("T1_CHQ1_RECEIVED", ok1a, f"103.01={_acc_bal('ACC-103-1')}, AR={_acc_bal('ACC-104')}, C1={_cust_bal('CHQ-C1')}"))

        deposit_cheque_atomic({"id": c1["id"], "bank_account_id": "ACC-102-1", "deposit_date": "2026-06-08", "user_id": fx["user_id"]})
        ok1b = _acc_bal("ACC-103-1") == DEC_0 and _acc_bal("ACC-103-2") == Decimal("18000.0000") and _acc_bal("ACC-102-1") == Decimal("100000.0000")
        checks.append(("T1_CHQ1_DEPOSITED", ok1b, f"103.01={_acc_bal('ACC-103-1')}, 103.02={_acc_bal('ACC-103-2')}, Bank={_acc_bal('ACC-102-1')}"))

        clear_cheque_atomic({"id": c1["id"], "cleared_date": "2026-06-11", "user_id": fx["user_id"]})
        ok1c = _acc_bal("ACC-103-2") == DEC_0 and _acc_bal("ACC-102-1") == Decimal("118000.0000")
        checks.append(("T1_CHQ1_CLEARED", ok1c, f"103.02={_acc_bal('ACC-103-2')}, Bank={_acc_bal('ACC-102-1')}"))

        ok1g, d1g = _expect_err(lambda: bounce_cheque_atomic({"id": c1["id"], "bounced_date": "2026-06-12", "user_id": fx["user_id"]}), "BounceCleared")
        checks.append(("T1_CHQ1_IMMUTABLE_GUARD", ok1g, d1g))

        # T2: Cheque #2 Lifecycle (Received -> Deposited -> Bounced)
        c2 = receive_cheque_atomic({"cheque_number": "CHK-88002", "customer_id": "CHQ-C2", "bank_name": "بنك الكريمي", "amount": 12000, "issue_date": "2026-06-12", "due_date": "2026-06-15", "user_id": fx["user_id"]})
        deposit_cheque_atomic({"id": c2["id"], "bank_account_id": "ACC-102-1", "deposit_date": "2026-06-14", "user_id": fx["user_id"]})
        bounce_cheque_atomic({"id": c2["id"], "bounced_date": "2026-06-16", "reason": "عدم كفاية الرصيد", "user_id": fx["user_id"]})
        ok2 = _acc_bal("ACC-103-1") == DEC_0 and _acc_bal("ACC-103-2") == DEC_0 and _acc_bal("ACC-104") == Decimal("12000.0000") and _cust_bal("CHQ-C2") == Decimal("12000.0000") and _acc_bal("ACC-102-1") == Decimal("118000.0000")
        checks.append(("T2_CHQ2_BOUNCED_AR_RESTORED", ok2, f"103.02={_acc_bal('ACC-103-2')}, AR={_acc_bal('ACC-104')}, C2={_cust_bal('CHQ-C2')}, Bank={_acc_bal('ACC-102-1')}"))

        ok2g, d2g = _expect_err(lambda: clear_cheque_atomic({"id": c2["id"], "cleared_date": "2026-06-17", "user_id": fx["user_id"]}), "ClearBounced")
        checks.append(("T2_CHQ2_BOUNCED_LOCKED", ok2g, d2g))

        # T3: Deposit in Transit (5,000) + Bank Statement Import + Reconciliation + Unrecorded Bank Fee (350)
        add_voucher({"voucher_type": "سند قبض", "amount": 5000, "currency": "YER", "date": "2026-06-28", "account_id": "ACC-102-1", "target_account_id": "ACC-101-1", "party_name": "إيداع نقدي بالطريق للبنك", "user_id": fx["user_id"]})
        imp = import_bank_statement_atomic({
            "bank_account_id": "ACC-102-1", "statement_date": "2026-06-30",
            "opening_statement_balance": 100000, "closing_statement_balance": 117650,
            "user_id": fx["user_id"],
            "lines": [
                {"line_date": "2026-06-11", "description": "تحصيل شيك CHK-88001", "reference": "CHK-88001", "credit": 18000, "line_type": "Transaction"},
                {"line_date": "2026-06-30", "description": "عمولة إدارة حساب بنكي يونيو", "reference": "FEE-06", "debit": 350, "line_type": "Bank_Fee"},
            ],
        })
        rec = reconcile_bank_statement_atomic({"reconciliation_id": imp["id"], "user_id": fx["user_id"]})
        fee_bal, bank_after = _acc_bal("ACC-509"), _acc_bal("ACC-102-1")
        ok3 = (
            rec["status"] == "Reconciled" and rec["difference"] == 0.0
            and rec["matched_count"] == 2 and rec["deposits_in_transit"] == 5000.0
            and fee_bal == Decimal("350.0000") and bank_after == Decimal("122650.0000")
        )
        checks.append(("T3_BANK_RECON_AND_FEES", ok3, f"status={rec['status']}, diff={rec['difference']}, DIT={rec['deposits_in_transit']}, ACC-509={fee_bal}, Bank={bank_after}"))

        # T4: Global Financial Integrity (TB, BS, CF IAS 7, Radar 5-Eq, SQL Q1..Q10)
        tb = get_trial_balance_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        bs = get_balance_sheet_pg({"end_date": "2026-06-30"})
        cf = get_cash_flow_statement_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        radar = check_accounting_integrity()
        recons = _run_sql_reconciliations()
        checks.append(("T4_TB_BS_CF_ZERO_DIFF", tb["is_balanced"] and tb["diff"] == 0.0 and bs["isBalanced"] and bs["diff"] == 0.0 and cf["isReconciled"] and cf["diff"] == 0.0, f"TB={tb['diff']}, BS={bs['diff']}, CF={cf['diff']}"))
        checks.append(("T4_INTEGRITY_RADAR", radar["overall_status"] == "HEALTHY", f"status={radar['overall_status']} | " + ", ".join(f"{e['id']}={e['diff']}" for e in radar["equations"])))
        bad_q = [(c, d) for c, d, _ in recons if d > (Decimal("0.05") if c == "Q5_INVENTORY_VAL" else DEC_0)]
        checks.append(("T4_SQL_Q1_TO_Q10", len(bad_q) == 0, "ALL 10 QUERIES ZERO DIFF" if not bad_q else f"FAILED: {bad_q}"))
    finally:
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "Phase-B Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))

    failed = sum(1 for _, ok, _ in checks if not ok)
    print("==========================================================================")
    print(" PHASE B AUDIT REPORT: CHEQUES LIFECYCLE & BANK RECONCILIATION")
    print("==========================================================================")
    for name, ok, det in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:28s} | {det}")
    verdict = "PASS" if failed == 0 and len(checks) > 0 else "FAIL"
    print("")
    print(f"=== FINAL VERDICT: {verdict} | CHECKS={len(checks)-failed}/{len(checks)} | ELAPSED={time.monotonic()-t0:.1f}s | ZERO_POLLUTION=True ===")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()