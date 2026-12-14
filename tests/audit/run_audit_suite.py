# tests/audit/run_audit_suite.py
# Permanent Zero-Pollution DBA, CPA, AppSec & Perf Audit Suite Runner (41/41: T1..R2 + MT1..MT2 + SEC1..SEC4 + PERF1..PERF3 + INT1..INT2 + DR1 + OBS1..OBS2)

import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from services.pg.db_pool import get_db_cursor
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import snapshot_clean_state, restore_clean_state, assert_zero_pollution
from tests.audit.test_precision_and_constraints import (
    run_t1_precision_and_repeating_decimals,
    run_t2_orphans_and_hard_delete_block,
    run_t3_db_and_api_imbalance_break,
)
from tests.audit.test_acid_and_concurrency import (
    run_t4_mid_posting_failure_rollback,
    run_t5_concurrent_double_post_race,
)
from tests.audit.test_coa_and_periods import (
    run_f1_coa_hierarchy_and_guards,
    run_f2_fiscal_periods_and_locks,
)
from tests.audit.test_opening_balances import run_f3_opening_balances_and_trial_balance
from tests.audit.test_p2p_cycle import (
    run_p1_landed_cost_and_settlement,
    run_p2_immutability_and_debit_note_return,
)
from tests.audit.test_products_and_pos import (
    run_s1_ready_products_pos_and_exchange,
    run_s2_pos_immutability_return_and_product_archive,
)
from tests.audit.test_uat_regressions import run_uat1_split_return_sec1_and_ui_contracts
from tests.audit.test_db_hardening import run_db1_schema_hygiene_indexes_and_timeouts
from tests.audit.test_orders_and_manufacturing import (
    run_m1_order_wip_delivery_and_reversals,
    run_m2_mfg_guards_and_tailor_liquidation,
)
from tests.audit.test_hr_expenses_and_vouchers import (
    run_e1_expenses_vouchers_and_reversals,
    run_e2_advances_payroll_fifo_and_guards,
)
from tests.audit.test_inventory_transfers_and_adjustments import (
    run_i1_warehouse_transfers_gl_and_reversal,
    run_i2_adjustments_immutability_and_stock_guards,
)
from tests.audit.test_inventory_costing_and_backdate import (
    run_i3_weighted_avg_costing_and_backdate_guard,
)
from tests.audit.test_financial_statements_and_closing import (
    run_r1_adjusting_entries_cost_centers_and_reversal,
    run_r2_financial_statements_cashflow_and_year_end_closing,
)
from tests.audit.test_internal_controls_and_pentest import (
    run_c1_audit_trail_lifecycle_and_immutability,
    run_c2_sod_rbac_api_bypass_penetration,
    run_c3_boundaries_concurrent_sequences_and_overflow,
)
from tests.audit.test_fixed_assets import (
    run_fa1_acquisition_straight_line_depreciation_and_cap,
    run_fa2_disposal_gain_loss_and_statement_reconciliation,
)
from tests.audit.test_multitenancy_adversarial import (
    run_mt1_erp_core_idor_spoofing_sqli_and_rls,
    run_mt2_satellites_storage_backup_and_concurrency,
)
from tests.audit.test_appsec_pentest import (
    run_sec1_media_idor_auth_and_traversal,
    run_sec2_auth_bruteforce_jwt_and_mass_assignment,
    run_sec3_sqli_uploads_and_error_masking,
    run_sec4_xss_sinks_and_formula_injection,
)
from tests.audit.test_performance_audit import (
    run_perf1_composite_rls_indexes_and_explain_plans,
    run_perf2_concurrent_api_sla_pool_and_memory_guard,
)
from tests.audit.test_modules_performance_audit import run_perf3_all_modules_indexes_and_single_trip
from tests.audit.test_integration_faults import run_int1_integration_faults_and_resilience
from tests.audit.test_integration_webhooks_contracts import run_int2_webhook_hardening_and_contracts
from tests.audit.test_disaster_recovery_drill import run_dr1_disaster_recovery_and_crash_drill
from tests.audit.test_observability_and_alerts import (
    run_obs1_structured_logs_tracing_and_pii_masking,
    run_obs2_readiness_probes_and_critical_alerts,
)
from tests.audit.test_sync_offline_resilience import run_sync1_offline_outbox_resilience
from tests.audit.test_sync_cloud_inbox import run_sync2_cloud_inbox_pull_and_isolation
from tests.audit.test_zatca_phase1_tlv import run_zatca1_tlv_qr_and_tax_profile
from tests.audit.test_tax_notes_zatca import run_zatca2_tax_credit_debit_notes


def run_reconciliation_10(cur):
    sql_text = (BASE_DIR / "sql" / "audit" / "reconciliation_queries.sql").read_text(encoding="utf-8")
    blocks = [b.strip() for b in sql_text.split("-- === ") if b.strip() and not b.strip().startswith("-- sql/audit")]
    assert len(blocks) == 10, f"Expected 10 reconciliation queries, got {len(blocks)}"
    for blk in blocks:
        cur.execute("\n".join(blk.splitlines()[1:]).strip())
        row = dict(cur.fetchone())
        for k, v in row.items():
            if k in ("diff_yer", "diff_val", "violation_count") and float(v or 0) != 0.0:
                raise AssertionError(f"Reconciliation mismatch in {blk.splitlines()[0]}: {row}")
    return len(blocks)


def _filter_tests(all_tests, only_raw):
    if not only_raw:
        return all_tests
    tokens = [t.strip().upper() for t in only_raw.split(",") if t.strip()]
    picked = [item for item in all_tests if any(item[0].upper().startswith(tok) or tok in item[0].upper() for tok in tokens)]
    if not picked:
        raise SystemExit(f"No audit tests matched --only={only_raw!r}. Run with --list to view valid names.")
    return picked


def main():
    parser = argparse.ArgumentParser(description="Little Princesses ERP Permanent Audit Suite")
    parser.add_argument("--only", default="", help="Comma-separated test prefixes/names (e.g. PERF3 or P1,P2 or SEC)")
    parser.add_argument("--list", action="store_true", help="List all audit tests and exit")
    args = parser.parse_args()
    all_tests = [
        ("T1_PRECISION_AND_REPEATING_DECIMALS", run_t1_precision_and_repeating_decimals),
        ("T2_ORPHANS_AND_HARD_DELETE_BLOCK", run_t2_orphans_and_hard_delete_block),
        ("T3_DB_AND_API_IMBALANCE_BREAK", run_t3_db_and_api_imbalance_break),
        ("T4_MID_POSTING_FAILURE_ROLLBACK", run_t4_mid_posting_failure_rollback),
        ("T5_CONCURRENT_DOUBLE_POST_RACE", run_t5_concurrent_double_post_race),
        ("F1_COA_HIERARCHY_AND_GUARDS", run_f1_coa_hierarchy_and_guards),
        ("F2_FISCAL_PERIODS_AND_LOCKS", run_f2_fiscal_periods_and_locks),
        ("F3_OPENING_BALANCES_AND_TRIAL_BALANCE", run_f3_opening_balances_and_trial_balance),
        ("P1_P2P_LANDED_COST_AND_SETTLEMENT", run_p1_landed_cost_and_settlement),
        ("P2_P2P_LOCK_AND_DEBIT_NOTE_RETURN", run_p2_immutability_and_debit_note_return),
        ("S1_READY_PRODUCTS_POS_AND_EXCHANGE", run_s1_ready_products_pos_and_exchange),
        ("S2_POS_LOCK_RETURN_AND_PROD_ARCHIVE", run_s2_pos_immutability_return_and_product_archive),
        ("M1_ORDER_WIP_DELIVERY_AND_REVERSALS", run_m1_order_wip_delivery_and_reversals),
        ("M2_MFG_GUARDS_AND_TAILOR_LIQUIDATION", run_m2_mfg_guards_and_tailor_liquidation),
        ("E1_EXPENSES_VOUCHERS_AND_REVERSALS", run_e1_expenses_vouchers_and_reversals),
        ("E2_ADVANCES_PAYROLL_FIFO_AND_GUARDS", run_e2_advances_payroll_fifo_and_guards),
        ("I1_WAREHOUSE_TRANSFERS_GL_AND_REVERSAL", run_i1_warehouse_transfers_gl_and_reversal),
        ("I2_ADJUSTMENTS_IMMUTABILITY_AND_GUARDS", run_i2_adjustments_immutability_and_stock_guards),
        ("I3_WEIGHTED_AVG_COSTING_AND_BACKDATE", run_i3_weighted_avg_costing_and_backdate_guard),
        ("C1_AUDIT_TRAIL_LIFECYCLE_AND_IMMUTABILITY", run_c1_audit_trail_lifecycle_and_immutability),
        ("C2_SOD_RBAC_API_BYPASS_PENETRATION", run_c2_sod_rbac_api_bypass_penetration),
        ("C3_BOUNDARIES_CONCURRENT_SEQ_AND_OVERFLOW", run_c3_boundaries_concurrent_sequences_and_overflow),
        ("FA1_FIXED_ASSET_ACQ_DEPR_AND_SALVAGE_CAP", run_fa1_acquisition_straight_line_depreciation_and_cap),
        ("FA2_FIXED_ASSET_DISPOSAL_GAIN_AND_LOSS", run_fa2_disposal_gain_loss_and_statement_reconciliation),
        ("R1_ADJUSTING_COST_CENTERS_AND_REVERSAL", run_r1_adjusting_entries_cost_centers_and_reversal),
        ("R2_FINANCIAL_STATEMENTS_CF_AND_CLOSING", run_r2_financial_statements_cashflow_and_year_end_closing),
        ("MT1_MULTITENANCY_IDOR_SPOOF_SQLI_RLS", run_mt1_erp_core_idor_spoofing_sqli_and_rls),
        ("MT2_SATELLITES_STORAGE_BACKUP_CONCURRENCY", run_mt2_satellites_storage_backup_and_concurrency),
        ("SEC1_MEDIA_IDOR_AUTH_AND_TRAVERSAL", run_sec1_media_idor_auth_and_traversal),
        ("SEC2_AUTH_BRUTEFORCE_JWT_AND_MASS_ASSIGN", run_sec2_auth_bruteforce_jwt_and_mass_assignment),
        ("SEC3_SQLI_UPLOADS_AND_ERROR_MASKING", run_sec3_sqli_uploads_and_error_masking),
        ("SEC4_XSS_SINKS_AND_FORMULA_INJECTION", run_sec4_xss_sinks_and_formula_injection),
        ("PERF1_COMPOSITE_RLS_INDEXES_AND_EXPLAIN", run_perf1_composite_rls_indexes_and_explain_plans),
        ("PERF2_CONCURRENT_API_SLA_POOL_AND_RAM", run_perf2_concurrent_api_sla_pool_and_memory_guard),
        ("PERF3_ALL_MODULES_INDEXES_AND_SINGLE_TRIP", run_perf3_all_modules_indexes_and_single_trip),
        ("INT1_INTEGRATION_FAULTS_AND_RESILIENCE", run_int1_integration_faults_and_resilience),
        ("INT2_WEBHOOK_HARDENING_AND_CONTRACTS", run_int2_webhook_hardening_and_contracts),
        ("DR1_DISASTER_RECOVERY_AND_CRASH_DRILL", run_dr1_disaster_recovery_and_crash_drill),
        ("OBS1_STRUCTURED_LOGS_TRACING_AND_PII", run_obs1_structured_logs_tracing_and_pii_masking),
        ("OBS2_READINESS_PROBES_AND_ALERTS", run_obs2_readiness_probes_and_critical_alerts),
        ("SYNC1_OFFLINE_OUTBOX_RESILIENCE", run_sync1_offline_outbox_resilience),
        ("SYNC2_CLOUD_INBOX_PULL_AND_ISOLATION", run_sync2_cloud_inbox_pull_and_isolation),
        ("ZATCA1_TLV_QR_AND_TAX_PROFILE", run_zatca1_tlv_qr_and_tax_profile),
        ("ZATCA2_TAX_CREDIT_DEBIT_NOTES", run_zatca2_tax_credit_debit_notes),
        ("UAT1_SPLIT_RETURN_SEC1_AND_UI_CONTRACTS", run_uat1_split_return_sec1_and_ui_contracts),
        ("DB1_SCHEMA_HYGIENE_INDEXES_AND_TIMEOUTS", run_db1_schema_hygiene_indexes_and_timeouts),
    ]
    if args.list:
        for i, (tname, _) in enumerate(all_tests, 1):
            print(f"{i:02d}. {tname}")
        return
    tests = _filter_tests(all_tests, args.only)
    snap = snapshot_clean_state()
    mode_lbl = f"SELECTIVE:{args.only} ({len(tests)}/{len(all_tests)})" if args.only else f"{len(tests)}/{len(all_tests)}"
    lines = [f"=== PERMANENT DBA & CPA AUDIT SUITE (tests/audit/ - {mode_lbl}) ==="]
    passed = 0
    try:
        for idx, (name, fn) in enumerate(tests, 1):
            print(f"[{idx:02d}/{len(tests)}] Running {name}...", flush=True)
            try:
                detail = fn()
                passed += 1
                msg = f"  [PASS] {name} | {detail}"
            except Exception as exc:
                msg = f"  [FAIL] {name} | {type(exc).__name__}: {exc}"
            lines.append(msg)
            print(msg, flush=True)
    finally:
        restore_clean_state(snap)

    with get_db_cursor(commit=False) as cur:
        counts = assert_zero_pollution(
            cur, "Post-cleanup",
            expected_idem_count=len(snap["pre_idem_keys"]),
            expected_coa_count=len(snap["pre_coa_ids"]),
            expected_periods_count=len(snap["pre_periods"]),
        )
        q_cnt = run_reconciliation_10(cur)
    radar = check_accounting_integrity()
    radar_ok = radar.get("overall_status") == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar.get("equations", []))
    assert radar_ok, f"Integrity radar unhealthy: {radar}"

    lines.append(f"  [PASS] RECONCILIATION_QUERIES | {q_cnt}/10 queries = 0.0 diff")
    lines.append(f"  [PASS] INTEGRITY_RADAR | status={radar.get('overall_status')}, all_diffs=0.0")
    lines.append(f"  [PASS] ZERO_POLLUTION_PROOF | ZERO_POLLUTION=True, counts_sum={sum(counts.values())}, coa={len(snap['pre_coa_ids'])}, periods={len(snap['pre_periods'])}")
    lines.append(f"\n=== AUDIT SUITE SUMMARY: {passed}/{len(tests)} PASS | ZERO_POLLUTION=True ===")
    report = "\n".join(lines)
    print(report)
    if passed != len(tests):
        sys.exit(1)


if __name__ == "__main__":
    main()
