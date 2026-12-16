# tests/audit/test_budgets_variance.py
# Wave 37 Permanent Audit Check #57 (BUD1): Operating Budgets, Concurrency Transfers, Expense Guard & Variance
# Architectural Standards: Strictly <= 200 lines, ZERO_POLLUTION=True

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from services.pg.db_pool import get_db_cursor
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_audit_chain import verify_audit_chain_integrity
from services.pg.pg_budget_engine import (
    create_budget, activate_budget, update_budget_control_mode, transfer_budget_allocation,
)
from services.pg.pg_budget_queries import get_budget_detail, get_budget_vs_actual_report
from services.pg.pg_delivery_cogs import refresh_chart_balances_atomic
from services.pg.pg_expenses_post import post_expense_to_ledger

_TEST_YEAR = 2031
_TEST_CODE_1 = "BUD-W37-AUDIT-A"
_TEST_CODE_2 = "BUD-W37-AUDIT-B"


def _resolve_test_refs(cur):
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND account_code LIKE '5%' ORDER BY account_code ASC LIMIT 2;")
    exp_accs = [r["id"] for r in cur.fetchall()]
    assert len(exp_accs) >= 2, f"Need >=2 postable 5xx accounts, found {exp_accs}"
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND account_code LIKE '101%' ORDER BY current_balance DESC, account_code ASC LIMIT 1;")
    cash_acc = cur.fetchone()["id"]
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND account_code LIKE '3%' ORDER BY account_code ASC LIMIT 1;")
    eq_acc = cur.fetchone()["id"]
    cur.execute("SELECT id FROM public.cost_centers ORDER BY id ASC LIMIT 2;")
    ccs = [r["id"] for r in cur.fetchall()]
    assert len(ccs) >= 2, f"Need >=2 cost centers, found {ccs}"
    cur.execute("SELECT id FROM public.users ORDER BY id ASC LIMIT 1;")
    u_row = cur.fetchone()
    return exp_accs[0], exp_accs[1], cash_acc, eq_acc, ccs[0], ccs[1], (u_row["id"] if u_row else None)


def _fund_rollback_cash(cur, cash_acc, eq_acc, entry_date, uid):
    amt, zero = Decimal("500.0000"), Decimal("0")
    post_journal_entry_atomic(
        cur, entry_id="JV-BUD1-CASH-FUND", entry_no="JV-BUD1-CASH-FUND", entry_date=entry_date,
        description="BUD1 rollback-only cash funding", debit_account_id=cash_acc, credit_account_id=eq_acc,
        amount=amt, base_amount=amt, ref_type="OpeningBalance", ref_id="BUD1-FUND",
        currency="YER", exchange_rate=Decimal("1"), notes="BUD1 CI zero-balance funding", created_by=uid,
        lines=[(cash_acc, "BUD1 cash Dr", amt, zero, amt, zero), (eq_acc, "BUD1 equity Cr", zero, amt, zero, amt)],
    )
    refresh_chart_balances_atomic(cur)


def _seed_draft_expense(cur, exp_id, amount, exp_date, acc_id, cash_acc, cc_id):
    cur.execute(
        """
        INSERT INTO public.expenses (
            id, expense_no, category, amount, currency, exchange_rate, base_amount,
            date, payment_method, account_id, source_account_id, status,
            cost_center, cost_center_id, subtotal_amount, tax_amount, discount_amount, net_amount
        ) VALUES (%s, %s, 'BUD1 Test Expense', %s, 'YER', 1, %s, %s, 'Cash', %s, %s, 'draft', %s, %s, %s, 0, 0, %s);
        """,
        (exp_id, exp_id, amount, amount, exp_date, acc_id, cash_acc, cc_id, cc_id, amount, amount),
    )


def _worker_transfer(args):
    bid, from_id, to_id, amt, idx = args
    try:
        transfer_budget_allocation(
            {"budget_id": bid, "from_line_id": from_id, "to_line_id": to_id, "amount": amt, "reason": f"W37 race #{idx}"},
            actor="BUD1_AUDIT",
        )
        return True
    except ValueError as exc:
        if "INSUFFICIENT_BUDGET_LINE" in str(exc):
            return False
        raise


def run_bud1_budgets_variance_and_cost_center_control():
    """Verifies single-active-year, concurrent zero-sum transfers, immutability, ADVISORY/HARD_BLOCK & variance."""
    with get_db_cursor(commit=False) as cur:
        acc1, acc2, cash_acc, eq_acc, cc1, cc2, uid = _resolve_test_refs(cur)
        pre_chain = verify_audit_chain_integrity(cur=cur)
        assert pre_chain["valid"], f"Pre-flight audit chain invalid: {pre_chain}"
        pre_total = int(pre_chain["total_count"])
        cur.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM public.audit_logs;")
        pre_max_audit_id = int(cur.fetchone()["max_id"])
        cur.execute("SELECT last_value, is_called FROM public.audit_logs_id_seq;")
        pre_seq_state = dict(cur.fetchone())

    created_budgets = []
    try:
        b1 = create_budget({
            "budget_code": _TEST_CODE_1, "name": "Wave 37 Audit Budget A", "fiscal_year": _TEST_YEAR,
            "control_mode": "HARD_BLOCK",
            "lines": [
                {"account_id": acc1, "cost_center_id": cc1, "period_month": 6, "planned_amount": "100.0000"},
                {"account_id": acc2, "cost_center_id": cc2, "period_month": 6, "planned_amount": "50.0000"},
            ],
        }, actor="BUD1_AUDIT")
        created_budgets.append(b1["id"])
        l1_id, l2_id = b1["lines"][0]["id"], b1["lines"][1]["id"]
        activate_budget({"budget_id": b1["id"], "control_mode": "HARD_BLOCK"}, actor="BUD1_AUDIT")

        b2 = create_budget({"budget_code": _TEST_CODE_2, "name": "Wave 37 Duplicate Active", "fiscal_year": _TEST_YEAR}, actor="BUD1_AUDIT")
        created_budgets.append(b2["id"])
        dup_blocked = False
        try:
            activate_budget({"budget_id": b2["id"]}, actor="BUD1_AUDIT")
        except ValueError:
            dup_blocked = True
        assert dup_blocked, "Allowed activating two budgets in the same fiscal year!"

        jobs = [(b1["id"], l1_id, l2_id, "25.0000", i) for i in range(6)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(_worker_transfer, jobs))
        assert outcomes.count(True) == 4 and outcomes.count(False) == 2, f"Concurrency race mismatch: {outcomes}"

        tx_back = transfer_budget_allocation(
            {"budget_id": b1["id"], "from_line_id": l2_id, "to_line_id": l1_id, "amount": "60.0000", "reason": "rebalance"},
            actor="BUD1_AUDIT",
        )
        detail = get_budget_detail(b1["id"])
        rev_map = {ln["id"]: Decimal(str(ln["revised_amount"])) for ln in detail["lines"]}
        assert rev_map[l1_id] == Decimal("60.0") and rev_map[l2_id] == Decimal("90.0") and sum(rev_map.values()) == Decimal("150.0")

        exp_date = f"{_TEST_YEAR}-06-15"
        with get_db_cursor(commit=False) as cur:
            immut_blocked = False
            cur.execute("SAVEPOINT sp_immut;")
            try:
                cur.execute("DELETE FROM public.budget_transfers WHERE id = %s;", (tx_back["transfer_id"],))
            except Exception:
                immut_blocked = True
                cur.execute("ROLLBACK TO SAVEPOINT sp_immut;")
            assert immut_blocked, "budget_transfers immutability trigger failed to block DELETE!"

            cur.execute(
                "INSERT INTO public.fiscal_periods (period_key, start_date, end_date, is_locked, notes, tenant_id) "
                "VALUES (%s, %s, %s, FALSE, %s, COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01')) "
                "ON CONFLICT DO NOTHING;",
                (f"{_TEST_YEAR}-06", f"{_TEST_YEAR}-06-01", f"{_TEST_YEAR}-06-30", "BUD1 rollback-only period"),
            )
            _fund_rollback_cash(cur, cash_acc, eq_acc, f"{_TEST_YEAR}-06-01", uid)

            update_budget_control_mode({"budget_id": b1["id"], "control_mode": "ADVISORY"}, actor="BUD1_AUDIT", cur=cur)
            _seed_draft_expense(cur, "EXP-BUD1-001", "70.0000", exp_date, acc1, cash_acc, cc1)
            res1 = post_expense_to_ledger(cur, {"id": "EXP-BUD1-001"}, user_id=uid)
            assert res1.get("budget_warning") and res1["budget_warning"]["over_amount"] == 10.0, f"Missing ADVISORY warning: {res1}"

            rep1 = get_budget_vs_actual_report({"budget_id": b1["id"]}, cur=cur)
            row1 = next(r for r in rep1["rows"] if r["line_id"] == l1_id)
            assert row1["actual_amount"] == 70.0 and row1["variance_amount"] == -10.0 and row1["status"] == "EXCEEDED", f"Bad variance: {row1}"

            update_budget_control_mode({"budget_id": b1["id"], "control_mode": "HARD_BLOCK"}, actor="BUD1_AUDIT", cur=cur)
            _seed_draft_expense(cur, "EXP-BUD1-002", "10.0000", exp_date, acc1, cash_acc, cc1)
            hard_blocked = False
            cur.execute("SAVEPOINT sp_hb;")
            try:
                post_expense_to_ledger(cur, {"id": "EXP-BUD1-002"}, user_id=uid)
            except ValueError as exc:
                hard_blocked = "BUDGET_EXCEEDED" in str(exc)
                cur.execute("ROLLBACK TO SAVEPOINT sp_hb;")
            assert hard_blocked, "HARD_BLOCK failed to reject over-budget expense!"

            transfer_budget_allocation({"budget_id": b1["id"], "from_line_id": l2_id, "to_line_id": l1_id, "amount": "20.0000", "reason": "cover exp2"}, actor="BUD1_AUDIT", cur=cur)
            res2 = post_expense_to_ledger(cur, {"id": "EXP-BUD1-002"}, user_id=uid)
            assert res2["status"] == "posted" and "budget_warning" not in res2, f"Expected clean post after transfer: {res2}"

            rep2 = get_budget_vs_actual_report({"budget_id": b1["id"]}, cur=cur)
            row2 = next(r for r in rep2["rows"] if r["line_id"] == l1_id)
            assert row2["revised_amount"] == 80.0 and row2["actual_amount"] == 80.0 and row2["variance_amount"] == 0.0 and row2["status"] == "WARNING"
            cur.connection.rollback()
    finally:
        with get_db_cursor(commit=True, system_bypass=True) as cl:
            cl.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
            for bid in created_budgets:
                cl.execute("DELETE FROM public.budget_transfers WHERE budget_id = %s;", (bid,))
                cl.execute("DELETE FROM public.budget_lines WHERE budget_id = %s;", (bid,))
                cl.execute("DELETE FROM public.budgets WHERE id = %s;", (bid,))
            cl.execute("DELETE FROM public.audit_logs WHERE id > %s AND entity_type IN ('budgets', 'budget_transfers');", (pre_max_audit_id,))
            cl.execute("SELECT setval('public.audit_logs_id_seq', %s, %s);", (pre_seq_state["last_value"], pre_seq_state["is_called"]))
        final_chain = verify_audit_chain_integrity()
        assert final_chain["valid"] and final_chain["total_count"] == pre_total, f"Zero-pollution audit chain drift: {final_chain}"

    return "SingleActiveYear+ConcurrentTransfers(4/6,ZeroSum)+ImmutableTransfers+ADVISORY+HARD_BLOCK+VarianceGLMatch+ZERO_POLLUTION=True"
