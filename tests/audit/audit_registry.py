# tests/audit/audit_registry.py
# Unified 52-Point Permanent DBA, CPA, AppSec, Perf, Sync, ZATCA, Treasury, VAT & Concurrency Registry
# Architectural Standards: Strictly <= 220 lines per file

import contextlib
import importlib
import io
import sys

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
from tests.audit.wave28_concurrency_verifier import run_wave28_zero_pollution_race_proof
from tests.audit.test_data1_zero_loss import run_data1_e2e_zero_data_loss_contract
from tests.audit.test_sec5_db_security_hardening import run_sec5_db_rbac_rls_and_crypto_hardening
from tests.audit.test_fx_revaluation import run_fx2_unrealized_revaluation_ias21
from tests.audit.test_ar_aging_credit_alloc import run_ar1_aging_credit_limits_and_alloc
from tests.audit.test_mfg_bom_variance import run_mfg3_bom_standard_vs_actual_variance_and_scrap
from tests.audit.test_audit_hash_chain import run_aud2_hash_chained_audit_log_and_export
from tests.audit.test_budgets_variance import run_bud1_budgets_variance_and_cost_center_control
from tests.audit.test_sec6_soc2_controls import run_sec6_mfa_jwt_revocation_and_pii_encryption
from tests.audit.test_hr3_accruals_payslip import run_hr3_eosb_leave_accruals_and_payslip_immutability
from tests.audit.test_zatca_phase2 import run_zatca3_phase2_ubl_xml_ecdsa_and_clearance
from tests.audit.test_api1_openapi_contract import run_api1_openapi_schema_contract_and_compatibility
from tests.audit.test_ic1_intercompany import run_ic1_multi_branch_intercompany_and_consolidation
from tests.audit.test_perf4_soak_and_limit import run_perf4_sustained_soak_load_and_distributed_limit
from tests.audit.test_dr2_pitr_zero_downtime import run_dr2_pitr_wal_recovery_and_zero_downtime_mig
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
from tests.audit.test_inventory_costing_and_backdate import run_i3_weighted_avg_costing_and_backdate_guard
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


def _invalidate_ref_caches():
    try:
        from services.pg import ref_cache
        for key in ('currencies', 'accounts', 'warehouses', 'settings'):
            if hasattr(ref_cache, 'invalidate_ref'):
                ref_cache.invalidate_ref(key)
    except Exception:
        pass


def _make_isolated_runner(module_path: str, cli_args=None):
    """Runs an existing standalone zero-pollution audit script in-process without altering its CLI contract."""
    def _runner():
        _invalidate_ref_caches()
        mod = importlib.import_module(module_path)
        buf = io.StringIO()
        old_argv = sys.argv
        exit_code = 0
        sys.argv = [module_path, *(cli_args or [])]
        try:
            with contextlib.redirect_stdout(buf):
                mod.main()
        except SystemExit as exc:
            exit_code = int(exc.code) if isinstance(exc.code, int) else (0 if not exc.code else 1)
        finally:
            sys.argv = old_argv
            _invalidate_ref_caches()
        lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
        verdict = next((ln for ln in reversed(lines) if 'FINAL VERDICT' in ln), lines[-1] if lines else 'OK')
        if exit_code != 0:
            fails = [ln for ln in lines if '[FAIL]' in ln or '[FATAL' in ln][-4:]
            raise AssertionError(' | '.join(fails or [verdict]))
        return verdict.replace('=== ', '').replace(' ===', '')
    return _runner


# Tuple format: (test_name, callable, needs_clean_isolation)
ALL_AUDIT_TESTS = [
    ("T1_PRECISION_AND_REPEATING_DECIMALS", run_t1_precision_and_repeating_decimals, False),
    ("T2_ORPHANS_AND_HARD_DELETE_BLOCK", run_t2_orphans_and_hard_delete_block, False),
    ("T3_DB_AND_API_IMBALANCE_BREAK", run_t3_db_and_api_imbalance_break, False),
    ("T4_MID_POSTING_FAILURE_ROLLBACK", run_t4_mid_posting_failure_rollback, False),
    ("T5_CONCURRENT_DOUBLE_POST_RACE", run_t5_concurrent_double_post_race, False),
    ("F1_COA_HIERARCHY_AND_GUARDS", run_f1_coa_hierarchy_and_guards, False),
    ("F2_FISCAL_PERIODS_AND_LOCKS", run_f2_fiscal_periods_and_locks, False),
    ("F3_OPENING_BALANCES_AND_TRIAL_BALANCE", run_f3_opening_balances_and_trial_balance, False),
    ("P1_P2P_LANDED_COST_AND_SETTLEMENT", run_p1_landed_cost_and_settlement, False),
    ("P2_P2P_LOCK_AND_DEBIT_NOTE_RETURN", run_p2_immutability_and_debit_note_return, False),
    ("S1_READY_PRODUCTS_POS_AND_EXCHANGE", run_s1_ready_products_pos_and_exchange, False),
    ("S2_POS_LOCK_RETURN_AND_PROD_ARCHIVE", run_s2_pos_immutability_return_and_product_archive, False),
    ("M1_ORDER_WIP_DELIVERY_AND_REVERSALS", run_m1_order_wip_delivery_and_reversals, False),
    ("M2_MFG_GUARDS_AND_TAILOR_LIQUIDATION", run_m2_mfg_guards_and_tailor_liquidation, False),
    ("E1_EXPENSES_VOUCHERS_AND_REVERSALS", run_e1_expenses_vouchers_and_reversals, False),
    ("E2_ADVANCES_PAYROLL_FIFO_AND_GUARDS", run_e2_advances_payroll_fifo_and_guards, False),
    ("I1_WAREHOUSE_TRANSFERS_GL_AND_REVERSAL", run_i1_warehouse_transfers_gl_and_reversal, False),
    ("I2_ADJUSTMENTS_IMMUTABILITY_AND_GUARDS", run_i2_adjustments_immutability_and_stock_guards, False),
    ("I3_WEIGHTED_AVG_COSTING_AND_BACKDATE", run_i3_weighted_avg_costing_and_backdate_guard, False),
    ("C1_AUDIT_TRAIL_LIFECYCLE_AND_IMMUTABILITY", run_c1_audit_trail_lifecycle_and_immutability, False),
    ("C2_SOD_RBAC_API_BYPASS_PENETRATION", run_c2_sod_rbac_api_bypass_penetration, False),
    ("C3_BOUNDARIES_CONCURRENT_SEQ_AND_OVERFLOW", run_c3_boundaries_concurrent_sequences_and_overflow, False),
    ("FA1_FIXED_ASSET_ACQ_DEPR_AND_SALVAGE_CAP", run_fa1_acquisition_straight_line_depreciation_and_cap, False),
    ("FA2_FIXED_ASSET_DISPOSAL_GAIN_AND_LOSS", run_fa2_disposal_gain_loss_and_statement_reconciliation, False),
    ("R1_ADJUSTING_COST_CENTERS_AND_REVERSAL", run_r1_adjusting_entries_cost_centers_and_reversal, False),
    ("R2_FINANCIAL_STATEMENTS_CF_AND_CLOSING", run_r2_financial_statements_cashflow_and_year_end_closing, False),
    ("MT1_MULTITENANCY_IDOR_SPOOF_SQLI_RLS", run_mt1_erp_core_idor_spoofing_sqli_and_rls, False),
    ("MT2_SATELLITES_STORAGE_BACKUP_CONCURRENCY", run_mt2_satellites_storage_backup_and_concurrency, False),
    ("SEC1_MEDIA_IDOR_AUTH_AND_TRAVERSAL", run_sec1_media_idor_auth_and_traversal, False),
    ("SEC2_AUTH_BRUTEFORCE_JWT_AND_MASS_ASSIGN", run_sec2_auth_bruteforce_jwt_and_mass_assignment, False),
    ("SEC3_SQLI_UPLOADS_AND_ERROR_MASKING", run_sec3_sqli_uploads_and_error_masking, False),
    ("SEC4_XSS_SINKS_AND_FORMULA_INJECTION", run_sec4_xss_sinks_and_formula_injection, False),
    ("PERF1_COMPOSITE_RLS_INDEXES_AND_EXPLAIN", run_perf1_composite_rls_indexes_and_explain_plans, False),
    ("PERF2_CONCURRENT_API_SLA_POOL_AND_RAM", run_perf2_concurrent_api_sla_pool_and_memory_guard, False),
    ("PERF3_ALL_MODULES_INDEXES_AND_SINGLE_TRIP", run_perf3_all_modules_indexes_and_single_trip, False),
    ("INT1_INTEGRATION_FAULTS_AND_RESILIENCE", run_int1_integration_faults_and_resilience, False),
    ("INT2_WEBHOOK_HARDENING_AND_CONTRACTS", run_int2_webhook_hardening_and_contracts, False),
    ("DR1_DISASTER_RECOVERY_AND_CRASH_DRILL", run_dr1_disaster_recovery_and_crash_drill, False),
    ("OBS1_STRUCTURED_LOGS_TRACING_AND_PII", run_obs1_structured_logs_tracing_and_pii_masking, False),
    ("OBS2_READINESS_PROBES_AND_ALERTS", run_obs2_readiness_probes_and_critical_alerts, False),
    ("SYNC1_OFFLINE_OUTBOX_RESILIENCE", run_sync1_offline_outbox_resilience, False),
    ("SYNC2_CLOUD_INBOX_PULL_AND_ISOLATION", run_sync2_cloud_inbox_pull_and_isolation, False),
    ("ZATCA1_TLV_QR_AND_TAX_PROFILE", run_zatca1_tlv_qr_and_tax_profile, False),
    ("ZATCA2_TAX_CREDIT_DEBIT_NOTES", run_zatca2_tax_credit_debit_notes, False),
    ("UAT1_SPLIT_RETURN_SEC1_AND_UI_CONTRACTS", run_uat1_split_return_sec1_and_ui_contracts, False),
    ("DB1_SCHEMA_HYGIENE_INDEXES_AND_TIMEOUTS", run_db1_schema_hygiene_indexes_and_timeouts, False),
    ("TR1_TREASURY_TRANSFERS_NEG_CASH_AND_FX", _make_isolated_runner("tests.audit.test_treasury_and_fx_phase_a"), True),
    ("CHQ1_CHEQUES_LIFECYCLE_AND_BANK_RECON", _make_isolated_runner("tests.audit.test_cheques_and_bank_recon_phase_b"), True),
    ("VAT1_MULTI_RATE_VAT_AND_TAX_RETURN", _make_isolated_runner("tests.audit.test_vat_multi_rate_phase_c"), True),
    ("TVAT_API1_CHEQUES_RECON_VAT_HTTP_E2E", _make_isolated_runner("tests.audit.test_treasury_vat_api_e2e"), True),
    ("SIM1_FULL_YEAR_STATEFUL_CHAOS_SIM", _make_isolated_runner("tests.audit.run_full_year_simulation", ["--ops", "72"]), True),
    ("CONC1_WAVE28_CONCURRENCY_AND_LOCK_ORDER", run_wave28_zero_pollution_race_proof, False),
    ("DATA1_E2E_ZERO_DATA_LOSS_CONTRACT", run_data1_e2e_zero_data_loss_contract, False),
    ("SEC5_DB_RBAC_RLS_AND_CRYPTO_HARDENING", run_sec5_db_rbac_rls_and_crypto_hardening, False),
    ("FX2_UNREALIZED_FX_REVALUATION_IAS21", run_fx2_unrealized_revaluation_ias21, True),
    ("AR1_AGING_CREDIT_LIMITS_AND_MULTI_INVOICE_ALLOC", run_ar1_aging_credit_limits_and_alloc, False),
    ("MFG3_BOM_STANDARD_VS_ACTUAL_VARIANCE_AND_SCRAP", run_mfg3_bom_standard_vs_actual_variance_and_scrap, False),
    ("AUD2_HASH_CHAINED_AUDIT_LOG_AND_AUDITOR_EXPORT", run_aud2_hash_chained_audit_log_and_export, False),
    ("BUD1_BUDGETS_VARIANCE_AND_COST_CENTER_CONTROL", run_bud1_budgets_variance_and_cost_center_control, False),
    ("SEC6_MFA_JWT_REVOCATION_AND_PII_ENCRYPTION", run_sec6_mfa_jwt_revocation_and_pii_encryption, False),
    ("HR3_EOSB_LEAVE_ACCRUALS_AND_PAYSLIP_IMMUTABILITY", run_hr3_eosb_leave_accruals_and_payslip_immutability, False),
    ("ZATCA3_PHASE2_UBL_XML_ECDSA_AND_CLEARANCE", run_zatca3_phase2_ubl_xml_ecdsa_and_clearance, False),
    ("API1_OPENAPI_SCHEMA_CONTRACT_AND_COMPATIBILITY", run_api1_openapi_schema_contract_and_compatibility, False),
    ("IC1_MULTI_BRANCH_INTERCOMPANY_AND_CONSOLIDATION", run_ic1_multi_branch_intercompany_and_consolidation, False),
    ("PERF4_SUSTAINED_SOAK_LOAD_AND_DISTRIBUTED_LIMIT", run_perf4_sustained_soak_load_and_distributed_limit, False),
    ("DR2_PITR_WAL_RECOVERY_AND_ZERO_DOWNTIME_MIG", run_dr2_pitr_wal_recovery_and_zero_downtime_mig, False),
]
