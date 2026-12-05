# tests/audit/test_vat_multi_rate_phase_c.py
# Phase C Live Audit: Multi-Rate VAT (STANDARD 15%, EXEMPT 0%, ZERO_RATED 0%) on Purchases, POS Sales, Returns & VAT Report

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
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_orders_write import add_order
from services.pg.pg_pos_return import return_pos_order_atomic
from services.contracts_loader import VAT_STANDARD, VAT_EXEMPT, VAT_ZERO_RATED
from services.pg.pg_vat import get_vat_return_report_pg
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


def main():
    t0 = time.monotonic()
    ensure_base_system_seed()
    snap = snapshot_clean_state()
    checks = []
    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)
            cur.execute("SELECT id, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh = dict(cur.fetchone())

        toggle_fiscal_period("2026-06", is_locked=False, user_id=fx["user_id"], notes="Phase C VAT Audit")
        cap = add_account({
            "code": f"{fx['equity_parent_code']}.95", "name": "رأس مال اختبار ضريبة VAT",
            "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
            "normal_balance": "Credit", "is_group": False, "is_postable": True,
        })
        add_journal_entry({
            "date": "2026-06-01", "ref_type": "Opening", "ref_id": "OPEN-PHASE-C",
            "description": "قيد افتتاحي لاختبار ضريبة القيمة المضافة",
            "lines": [
                {"account_id": "ACC-101-1", "debit": 100000, "credit": 0},
                {"account_id": "ACC-102-1", "debit": 100000, "credit": 0},
                {"account_id": cap["id"], "debit": 0, "credit": 200000},
            ],
        })

        # T1: Mixed-Rate Purchase Invoice (STANDARD 15%: 2000 -> VAT 300 | EXEMPT 0%: 1000 | ZERO_RATED 0%: 1000)
        # Net Inventory Capitalized = 4,000 (IAS 2 excludes Input VAT 300); Gross Payable = 4,300
        pur = add_purchase({
            "supplier_name": "مورد أقمشة ضريبي شامل", "invoice_date": "2026-06-05",
            "currency": "YER", "payment_method": "آجل", "warehouse_id": wh["id"], "user_id": fx["user_id"],
            "items": [
                {"item_name": "قماش تفته خاضع 15%", "unit": "متر", "qty": 10, "cost": 200, "tax_category": VAT_STANDARD},
                {"item_name": "بطانة قطن معفى", "unit": "متر", "qty": 10, "cost": 100, "tax_category": VAT_EXEMPT},
                {"item_name": "خيوط تصدير صفري", "unit": "متر", "qty": 10, "cost": 100, "tax_category": VAT_ZERO_RATED},
            ],
        })
        in_vat_bal, ap_bal, inv_bal = _acc_bal("ACC-109"), _acc_bal("ACC-201"), _acc_bal(wh["account_id"])
        ok1 = (
            to_dec(pur["grand_total_yer"]) == Decimal("4300.0000")
            and in_vat_bal == Decimal("300.0000")
            and ap_bal == Decimal("4300.0000")
            and inv_bal == Decimal("4000.0000")
        )
        checks.append(("T1_PURCHASE_MIXED_VAT_IAS2", ok1, f"gross={pur['grand_total_yer']}, ACC-109={in_vat_bal}, AP={ap_bal}, Inv={inv_bal}"))

        # Seed Ready Product with 3 variants for Mixed-Rate POS Sales
        rp = create_ready_product_with_variants({
            "name": "فستان اختبار ضريبي متعدد الشرائح", "warehouse_id": wh["id"],
            "entry_date": "2026-06-06", "user_id": fx["user_id"],
            "variants": [
                {"age_size": "2-4Y", "color_name": "وردي", "cost_price": 3000, "selling_price": 8000, "stock_qty": 10},
                {"age_size": "4-6Y", "color_name": "أبيض", "cost_price": 2000, "selling_price": 5000, "stock_qty": 10},
                {"age_size": "6-8Y", "color_name": "ذهبي", "cost_price": 1500, "selling_price": 3000, "stock_qty": 10},
            ],
        })
        v_std, v_exm, v_zro = rp["variants"][0], rp["variants"][1], rp["variants"][2]

        # T2: Mixed-Rate POS Sale #1 (STANDARD 15%: 8000 -> VAT 1200 | EXEMPT: 5000 | ZERO_RATED: 3000)
        # Net Revenue = 16,000 | Output VAT = 1,200 | Gross Cash = 17,200
        sale1 = add_order({
            "is_pos": True, "order_date": "2026-06-10", "payment_method": "نقد (كاش)", "user_id": fx["user_id"],
            "items": [
                {"variant_id": v_std["id"], "quantity": 1, "unit_price": 8000, "tax_category": VAT_STANDARD},
                {"variant_id": v_exm["id"], "quantity": 1, "unit_price": 5000, "tax_category": VAT_EXEMPT},
                {"variant_id": v_zro["id"], "quantity": 1, "unit_price": 3000, "tax_category": VAT_ZERO_RATED},
            ],
        })
        out_vat1, rev1 = _acc_bal("ACC-204"), _acc_bal("ACC-401")
        ok2 = (
            to_dec(sale1["total_amount"]) == Decimal("17200.0000")
            and to_dec(sale1["tax"]) == Decimal("1200.0000")
            and out_vat1 == Decimal("1200.0000")
            and rev1 == Decimal("16000.0000")
        )
        checks.append(("T2_POS_SALE_MIXED_VAT", ok2, f"gross={sale1['total_amount']}, tax={sale1['tax']}, ACC-204={out_vat1}, Rev={rev1}"))

        # T3: Mixed-Rate POS Sale #2 (VAT 1,200) followed by Full POS Return -> Output VAT must return to 1,200
        sale2 = add_order({
            "is_pos": True, "order_date": "2026-06-12", "payment_method": "نقد (كاش)", "user_id": fx["user_id"],
            "items": [{"variant_id": v_std["id"], "quantity": 1, "unit_price": 8000, "tax_category": VAT_STANDARD}],
        })
        return_pos_order_atomic(sale2["id"], {"reason": "مرتجع فاتورة ضريبية", "return_date": "2026-06-14", "user_id": fx["user_id"]})
        out_vat2, rev2 = _acc_bal("ACC-204"), _acc_bal("ACC-401")
        checks.append(("T3_POS_RETURN_VAT_REVERSAL", out_vat2 == Decimal("1200.0000") and rev2 == Decimal("16000.0000"), f"ACC-204={out_vat2}, Rev={rev2}"))

        # T4: VAT Return Report vs Trial Balance (Output 1200 - Input 300 = Net Payable 900 == TB)
        vr = get_vat_return_report_pg({"start_date": "2026-06-01", "end_date": "2026-06-30"})
        ok4 = (
            vr["is_reconciled"] and vr["reconciliation_diff"] == 0.0
            and vr["output_vat"] == 1200.0 and vr["input_vat"] == 300.0 and vr["net_vat_payable"] == 900.0
            and vr["sales"][VAT_STANDARD]["taxable_base"] == 8000.0
            and vr["sales"][VAT_EXEMPT]["taxable_base"] == 5000.0
            and vr["sales"][VAT_ZERO_RATED]["taxable_base"] == 3000.0
            and vr["purchases"][VAT_STANDARD]["taxable_base"] == 2000.0
            and vr["purchases"][VAT_EXEMPT]["taxable_base"] == 1000.0
            and vr["purchases"][VAT_ZERO_RATED]["taxable_base"] == 1000.0
        )
        checks.append(("T4_VAT_REPORT_VS_TB", ok4, f"out={vr['output_vat']}, in={vr['input_vat']}, net={vr['net_vat_payable']}, TB_net={vr['trial_balance_net_vat']}, diff={vr['reconciliation_diff']}"))

        # T5: Global Financial Integrity (TB, BS, CF IAS 7, Radar 5-Eq, SQL Q1..Q10)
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
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "Phase-C Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))

    failed = sum(1 for _, ok, _ in checks if not ok)
    print("==========================================================================")
    print(" PHASE C AUDIT REPORT: MULTI-RATE VAT ENGINE (15% / EXEMPT / ZERO-RATED)")
    print("==========================================================================")
    for name, ok, det in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:28s} | {det}")
    verdict = "PASS" if failed == 0 and len(checks) > 0 else "FAIL"
    print("")
    print(f"=== FINAL VERDICT: {verdict} | CHECKS={len(checks)-failed}/{len(checks)} | ELAPSED={time.monotonic()-t0:.1f}s | ZERO_POLLUTION=True ===")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()