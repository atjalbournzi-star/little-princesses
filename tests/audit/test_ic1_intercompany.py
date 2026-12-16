# tests/audit/test_ic1_intercompany.py
# Wave 42 Permanent Audit Check #64 (IC1): Multi-Branch Accounting, Symmetric Intercompany Transfers,
# Consolidated Elimination, Immutability & Atomic IFRS Reversal (<= 200 LOC, ZERO_POLLUTION=True)

from datetime import date
from decimal import Decimal
import json
import uuid

from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_intercompany import (
    create_branch,
    post_intercompany_transfer,
    reverse_intercompany_transfer,
)
from services.pg.pg_consolidation_reports import (
    get_branch_or_consolidated_balance_sheet,
    get_branch_or_consolidated_income_statement,
    get_branch_or_consolidated_trial_balance,
)
from services.security.token_auth import generate_auth_token


def _resolve_test_accounts():
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id, account_code FROM public.chart_of_accounts "
            "WHERE is_postable = TRUE AND is_group = FALSE AND is_active = TRUE "
            "  AND account_code LIKE '101%%' ORDER BY account_code ASC LIMIT 2;"
        )
        cash_rows = cur.fetchall()
        if len(cash_rows) < 2:
            cur.execute(
                "SELECT id, account_code FROM public.chart_of_accounts "
                "WHERE is_postable = TRUE AND is_group = FALSE AND is_active = TRUE "
                "  AND account_code LIKE '1%%' AND account_code <> '110' ORDER BY account_code ASC LIMIT 2;"
            )
            cash_rows = cur.fetchall()
        cur.execute(
            "SELECT id, account_code FROM public.chart_of_accounts "
            "WHERE is_postable = TRUE AND is_group = FALSE AND is_active = TRUE "
            "  AND account_code LIKE '4%%' ORDER BY account_code ASC LIMIT 1;"
        )
        rev_row = cur.fetchone()
    assert len(cash_rows) >= 2 and rev_row is not None, "Missing postable cash/revenue accounts for IC1 audit"
    return cash_rows[0]["id"], cash_rows[1]["id"], rev_row["id"]


def _cleanup_ic1(branch_ids: list, transfer_ids: list, jv_ids: list):
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        if transfer_ids:
            cur.execute("ALTER TABLE public.intercompany_transfers DISABLE TRIGGER trg_guard_intercompany_immutability;")
            cur.execute("DELETE FROM public.intercompany_transfers WHERE id = ANY(%s);", (transfer_ids,))
            cur.execute("ALTER TABLE public.intercompany_transfers ENABLE TRIGGER trg_guard_intercompany_immutability;")
        if jv_ids:
            cur.execute("ALTER TABLE public.journal_entry_lines DISABLE TRIGGER trg_guard_journal_lines_immutability;")
            cur.execute("ALTER TABLE public.journal_entry_lines DISABLE TRIGGER trg_defer_guard_journal_entry_balance;")
            cur.execute("DELETE FROM public.journal_entry_lines WHERE entry_id = ANY(%s);", (jv_ids,))
            cur.execute("ALTER TABLE public.journal_entry_lines ENABLE TRIGGER trg_defer_guard_journal_entry_balance;")
            cur.execute("ALTER TABLE public.journal_entry_lines ENABLE TRIGGER trg_guard_journal_lines_immutability;")
            cur.execute("ALTER TABLE public.journal_entries DISABLE TRIGGER trg_guard_journal_entries_immutability;")
            cur.execute("DELETE FROM public.journal_entries WHERE id = ANY(%s);", (jv_ids,))
            cur.execute("ALTER TABLE public.journal_entries ENABLE TRIGGER trg_guard_journal_entries_immutability;")
        if branch_ids:
            cur.execute("DELETE FROM public.branches WHERE id = ANY(%s);", (branch_ids,))


def run_ic1_multi_branch_intercompany_and_consolidation():
    """Verifies Sana'a & Riyadh branches, symmetric IC transfer, consolidated elimination & ZERO_POLLUTION."""
    tag = uuid.uuid4().hex[:6].upper()
    today = date.today().isoformat()
    cash_san, cash_ruh, rev_acc = _resolve_test_accounts()
    base_bs = get_branch_or_consolidated_balance_sheet()
    base_is = get_branch_or_consolidated_income_statement({"start_date": today, "end_date": today})
    base_assets, base_liabs, base_profit = to_dec(base_bs["total_assets"]), to_dec(base_bs["total_liabilities"]), to_dec(base_is["net_profit"])

    branch_ids, transfer_ids, jv_ids = [], [], []
    try:
        # 1. Create two distinct branches (Sana'a YER + Riyadh SAR)
        br_san = create_branch({"code": f"SAN-{tag}", "name": "فرع صنعاء الاختباري", "country_code": "YE", "city": "صنعاء", "default_currency": "YER"})
        br_ruh = create_branch({"code": f"RUH-{tag}", "name": "فرع الرياض الاختباري", "country_code": "SA", "city": "الرياض", "default_currency": "SAR"})
        branch_ids.extend([br_san["id"], br_ruh["id"]])

        # 2. Post standalone revenue/cash entry in Sana'a branch (10,000.0000)
        with get_db_cursor(commit=True) as cur:
            fund_jv = post_journal_entry_atomic(
                cur, entry_no=f"JV-IC1-SEED-{tag}", entry_date=today, description="إيراد اختبار فرع صنعاء (IC1)",
                debit_account_id=cash_san, credit_account_id=rev_acc,
                amount=Decimal("10000.0000"), base_amount=Decimal("10000.0000"),
                ref_type="AuditIC1", ref_id=f"IC1-{tag}", branch_id=br_san["id"],
                lines=[
                    (cash_san, "نقدية فرع صنعاء", Decimal("10000.0000"), DEC_0, Decimal("10000.0000"), DEC_0),
                    (rev_acc, "إيراد فرع صنعاء", DEC_0, Decimal("10000.0000"), DEC_0, Decimal("10000.0000")),
                ],
            )
            jv_ids.append(fund_jv)

        # 3. Guard check: same-branch transfer must be rejected
        rejected_same = False
        try:
            post_intercompany_transfer({"from_branch_id": br_san["id"], "to_branch_id": br_san["id"], "from_account_id": cash_san, "to_account_id": cash_ruh, "amount": "100"})
        except ValueError:
            rejected_same = True
        assert rejected_same, "Same-branch intercompany transfer was not rejected"

        # 4. Post atomic symmetric intercompany transfer (1,000 SAR @ 1.500000 = 1,500.0000 base)
        ict = post_intercompany_transfer({
            "transfer_type": "CASH", "transfer_date": today,
            "from_branch_id": br_san["id"], "to_branch_id": br_ruh["id"],
            "from_account_id": cash_san, "to_account_id": cash_ruh,
            "amount": "1000.0000", "currency": "SAR", "exchange_rate": "1.500000",
            "description": "تحويل سيولة بين فرع صنعاء وفرع الرياض",
        })
        transfer_ids.append(ict["id"])
        jv_ids.extend([ict["from_jv_id"], ict["to_jv_id"]])
        assert ict["base_amount"] == "1500.0000" and ict["status"] == "Posted"

        # 5. Verify standalone balance sheets & trial balances for BOTH branches
        san_bs = get_branch_or_consolidated_balance_sheet({"branch_id": br_san["id"]})
        ruh_bs = get_branch_or_consolidated_balance_sheet({"branch_id": br_ruh["id"]})
        san_tb = get_branch_or_consolidated_trial_balance({"branch_id": br_san["id"]})
        ruh_tb = get_branch_or_consolidated_trial_balance({"branch_id": br_ruh["id"]})
        assert san_bs["is_balanced"] and san_bs["total_assets"] == "10000.0000" and san_bs["period_profit"] == "10000.0000"
        assert ruh_bs["is_balanced"] and ruh_bs["total_assets"] == "1500.0000" and ruh_bs["total_liabilities"] == "1500.0000"
        assert san_tb["is_balanced"] and ruh_tb["is_balanced"]

        # 6. Verify Consolidated Statements automatically eliminate intercompany balances (0.0000 inflation)
        con_bs = get_branch_or_consolidated_balance_sheet({"eliminate_intercompany": "true"})
        con_is = get_branch_or_consolidated_income_statement({"start_date": today, "end_date": today, "eliminate_intercompany": "true"})
        con_tb = get_branch_or_consolidated_trial_balance({"eliminate_intercompany": "true"})
        elim = con_bs["elimination_summary"]
        assert elim["is_fully_eliminated"] and elim["due_from_eliminated"] == "1500.0000" and elim["due_to_eliminated"] == "1500.0000"
        assert con_bs["is_balanced"] and con_tb["is_balanced"]
        assert to_dec(con_bs["total_assets"]) - base_assets == Decimal("10000.0000")
        assert to_dec(con_bs["total_liabilities"]) - base_liabs == DEC_0
        assert to_dec(con_is["net_profit"]) - base_profit == Decimal("10000.0000")

        # 7. Verify Immutability trigger blocks physical deletion
        del_blocked = False
        try:
            with get_db_cursor(commit=True) as cur:
                cur.execute("DELETE FROM public.intercompany_transfers WHERE id = %s;", (ict["id"],))
        except Exception as exc:
            del_blocked = "INTERCOMPANY_IMMUTABLE" in str(exc)
        assert del_blocked, "Immutability trigger failed to block DELETE on intercompany_transfers"

        # 8. Verify live API Zero-Float wire contract on /api/v1/accounting/consolidation/package
        from app import app as live_app
        with get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SELECT id, username, role, tenant_id FROM public.users WHERE is_active = TRUE ORDER BY id ASC LIMIT 5;")
            us = cur.fetchall()
        adm = next((u for u in us if str(u["role"]).lower() in ("admin", "super_admin", "المدير العام")), us[0])
        resp = live_app.test_client().get(
            "/api/v1/accounting/consolidation/package",
            headers={"Authorization": f"Bearer {generate_auth_token(dict(adm))}", "X-Tenant-ID": str(adm["tenant_id"])},
        )
        assert resp.status_code == 200 and json.loads(resp.get_data(as_text=True))["data"]["elimination_summary"]["is_fully_eliminated"]

        # 9. Verify Atomic IFRS Reversal restores branch & elimination balances to zero
        rev = reverse_intercompany_transfer(ict["id"], reason="اختبار عكس IC1")
        jv_ids.extend([rev["reversal_from_jv_id"], rev["reversal_to_jv_id"]])
        assert rev["status"] == "Reversed"
        post_rev_ruh = get_branch_or_consolidated_balance_sheet({"branch_id": br_ruh["id"]})
        assert post_rev_ruh["total_assets"] == "0.0000" and post_rev_ruh["total_liabilities"] == "0.0000"
    finally:
        _cleanup_ic1(branch_ids, transfer_ids, jv_ids)

    # 10. Strict ZERO_POLLUTION parity assertion against pre-test baseline
    after_bs = get_branch_or_consolidated_balance_sheet()
    assert to_dec(after_bs["total_assets"]) == base_assets and to_dec(after_bs["total_liabilities"]) == base_liabs
    return "Branches(SAN+RUH)+SymmetricIC(1500.0000)+StandaloneBal(2/2)+ConsolidatedElim(diff=0.0000)+Immutable+Reversal+ZERO_POLLUTION=True"
