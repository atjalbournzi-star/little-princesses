# tests/audit/test_fx_revaluation.py
# Wave 33 Permanent Gate 5 Check #53 (FX2): IAS 21 Unrealized FX Revaluation, Auto-Reversal & Guards
# Architectural Standards: Strictly <= 200 lines, ZERO_POLLUTION=True

from decimal import Decimal
from services.pg.db_pool import get_db_cursor, ensure_base_system_seed
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_accounts import add_account
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_fx_revaluation import preview_fx_revaluation, execute_fx_revaluation_atomic, list_fx_revaluation_runs
from services.pg.pg_financial_reports import get_trial_balance_pg, get_balance_sheet_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_delivery_cogs import refresh_chart_balances_atomic
from services.security.period_lock import toggle_fiscal_period
from tests.audit.audit_helpers import (
    snapshot_clean_state, restore_clean_state, assert_zero_pollution,
    get_live_fixtures, expect_guard_error, get_account_balance,
)


def _set_rate(code: str, rate: str):
    with get_db_cursor(commit=True) as cur:
        cur.execute("UPDATE public.currencies SET exchange_rate = %s WHERE code = %s;", (Decimal(rate), code))


def _seed_open_fx_ar(cust_id: str, ord_id: str, ar_acc: str, rev_acc: str, uid: str):
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO public.customers (id, name, phone, current_balance, status) "
            "VALUES (%s, %s, %s, 106000.0000, 'Active');",
            (cust_id, "عميل دولار FX2", "770053053"),
        )
        cur.execute(
            "INSERT INTO public.orders (id, order_no, customer_id, order_date, currency, exchange_rate, "
            "subtotal, discount, tax, total_amount, paid_amount, base_amount, status) "
            "VALUES (%s, 'ORD-FX2-001', %s, '2026-06-08'::date, 'USD', 530.000000, "
            "200.0000, 0.0000, 0.0000, 200.0000, 0.0000, 106000.0000, 'Delivered');",
            (ord_id, cust_id),
        )
        post_journal_entry_atomic(
            cur, entry_id="JV-FX2-AR1", entry_no="JV-FX2-AR1", entry_date="2026-06-08",
            description="مبيعات آجلة بالدولار لاختبار FX2", debit_account_id=ar_acc, credit_account_id=rev_acc,
            amount=Decimal("200.0000"), total_amount=Decimal("200.0000"), base_amount=Decimal("106000.0000"),
            ref_type="Order", ref_id=ord_id, currency="USD", exchange_rate=Decimal("530.000000"),
            created_by=uid,
            lines=[
                (ar_acc, "ذمم عملاء USD", Decimal("200.0000"), DEC_0, Decimal("106000.0000"), DEC_0),
                (rev_acc, "إيرادات USD", DEC_0, Decimal("200.0000"), DEC_0, Decimal("106000.0000")),
            ],
        )
        refresh_chart_balances_atomic(cur)


def run_fx2_unrealized_revaluation_ias21():
    ensure_base_system_seed()
    snap = snapshot_clean_state()
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT code, exchange_rate FROM public.currencies;")
        orig_rates = {r["code"]: str(r["exchange_rate"]) for r in cur.fetchall()}

    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)
            cur.execute("SELECT id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh_id = cur.fetchone()["id"]

        for p_key in ("2026-06", "2026-07", "2026-08"):
            toggle_fiscal_period(p_key, is_locked=False, user_id=fx["user_id"], notes="FX2 IAS21 Audit")

        cap = add_account({
            "code": f"{fx['equity_parent_code']}.96", "name": "رأس مال اختبار FX2",
            "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
            "normal_balance": "Credit", "is_group": False, "is_postable": True,
        })
        _set_rate("SAR", "140.000000")
        _set_rate("USD", "530.000000")

        # 1. Seed Foreign Cash (1000 SAR @ 140 + 500 USD @ 530), Open AR (200 USD @ 530), Open AP (100 USD @ 530)
        add_voucher({
            "voucher_type": "سند قبض", "amount": 1000, "currency": "SAR", "date": "2026-06-05",
            "account_id": "ACC-101-2", "target_account_id": cap["id"], "party_name": "إيداع ريال سعودي FX2", "user_id": fx["user_id"],
        })
        add_voucher({
            "voucher_type": "سند قبض", "amount": 500, "currency": "USD", "date": "2026-06-05",
            "account_id": "ACC-101-3", "target_account_id": cap["id"], "party_name": "إيداع دولار FX2", "user_id": fx["user_id"],
        })
        _seed_open_fx_ar("CUST-FX2-1", "ORD-FX2-1", fx["ar_acc"], fx["rev_acc"], fx["user_id"])
        add_purchase({
            "supplier_name": "مورد دولار FX2", "invoice_date": "2026-06-10", "currency": "USD",
            "payment_method": "آجل", "warehouse_id": wh_id, "user_id": fx["user_id"],
            "items": [{"item_name": "تفته تركي FX2", "unit": "متر", "qty": 10, "cost": 10}],
        })

        # 2. Period 1 (2026-06-30) Rate UP: SAR 140->145 (+5000), USD 530->540 (Cash +5000, AR +2000, AP -1000)
        up_rates = {"SAR": "145.000000", "USD": "540.000000"}
        prev1 = preview_fx_revaluation({"revaluation_date": "2026-06-30", "closing_rates": up_rates})
        assert to_dec(prev1["total_gain_base"]) == Decimal("12000.0000"), f"Preview1 gain mismatch: {prev1}"
        assert to_dec(prev1["total_loss_base"]) == Decimal("1000.0000"), f"Preview1 loss mismatch: {prev1}"

        run1 = execute_fx_revaluation_atomic({
            "revaluation_date": "2026-06-30", "closing_rates": up_rates, "user_id": fx["user_id"],
        })
        assert run1["status"] == "POSTED" and run1["journal_entry_id"] and run1["auto_reversal_entry_id"]
        assert run1["reversal_date"] == "2026-07-01"
        assert to_dec(run1["total_gain_base"]) == Decimal("12000.0000") and to_dec(run1["total_loss_base"]) == Decimal("1000.0000")

        # Duplicate period guard
        ok_dup, dup_msg = expect_guard_error(
            lambda: execute_fx_revaluation_atomic({"revaluation_date": "2026-06-30", "closing_rates": up_rates, "user_id": fx["user_id"]}),
            "Duplicate FX Revaluation Period",
        )
        assert ok_dup, dup_msg

        # Immutability trigger guard (DELETE/UPDATE on posted run)
        def _try_del():
            with get_db_cursor(commit=True) as c2:
                c2.execute("DELETE FROM public.fx_revaluation_runs WHERE id = %s;", (run1["id"],))
        ok_del, del_msg = expect_guard_error(_try_del, "DELETE posted fx_revaluation_run")
        assert ok_del, del_msg

        # Period 1 Statements (as of 2026-06-30, BEFORE July 1 auto-reversal)
        tb1 = get_trial_balance_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        bs1 = get_balance_sheet_pg({"end_date": "2026-06-30"})
        cf1 = get_cash_flow_statement_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        assert tb1["is_balanced"] and tb1["diff"] == 0.0, f"TB1 unbalanced: {tb1}"
        assert bs1["isBalanced"] and bs1["diff"] == 0.0, f"BS1 unbalanced: {bs1}"
        assert cf1["isReconciled"] and cf1["diff"] == 0.0, f"CF1 unreconciled: {cf1}"

        # Verify auto-reversal cancelled Period 1 PnL on 2026-07-01
        with get_db_cursor(commit=False) as cur:
            g_net = get_account_balance(cur, "ACC-402-2")
            l_net = get_account_balance(cur, "ACC-506-2")
        assert g_net == DEC_0 and l_net == DEC_0, f"Auto-reversal did not zero PnL: gain={g_net}, loss={l_net}"

        # 3. Period 2 (2026-07-31) Rate DOWN: SAR 140->135 (-5000), USD 530->520 (Cash -5000, AR -2000, AP +1000)
        down_rates = {"SAR": "135.000000", "USD": "520.000000"}
        run2 = execute_fx_revaluation_atomic({
            "revaluation_date": "2026-07-31", "closing_rates": down_rates, "user_id": fx["user_id"],
        })
        assert run2["status"] == "POSTED" and run2["reversal_date"] == "2026-08-01"
        assert to_dec(run2["total_gain_base"]) == Decimal("1000.0000") and to_dec(run2["total_loss_base"]) == Decimal("12000.0000")
        assert len(list_fx_revaluation_runs({"limit": 10})) >= 2

        tb2 = get_trial_balance_pg({"start_date": "2026-06-01", "end_date": "2026-07-31"})
        bs2 = get_balance_sheet_pg({"end_date": "2026-07-31"})
        cf2 = get_cash_flow_statement_pg({"start_date": "2026-06-01", "end_date": "2026-07-31"})
        radar = check_accounting_integrity()
        assert tb2["is_balanced"] and tb2["diff"] == 0.0, f"TB2 unbalanced: {tb2}"
        assert bs2["isBalanced"] and bs2["diff"] == 0.0, f"BS2 unbalanced: {bs2}"
        assert cf2["isReconciled"] and cf2["diff"] == 0.0, f"CF2 unreconciled: {cf2}"
        assert radar["overall_status"] == "HEALTHY", f"Radar unhealthy: {radar}"
    finally:
        for code, rate in orig_rates.items():
            _set_rate(code, rate)
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "FX2 Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))

    return "IAS21 up(gain=12000,loss=1000)+down(gain=1000,loss=12000), auto_rev=OK, dup+immut=BLOCKED, TB/BS/CF/Radar=0.0000"
