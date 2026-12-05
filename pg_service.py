"""
Little Princesses ERP - PostgreSQL Query Layer Facade
Architectural Facade re-exporting modular domain services from services/pg/.
Maintains 100% backward compatibility for all API consumers and scripts.
"""

from services.pg.db_pool import (
    get_db_cursor, execute_query, clean_num, clean_str,
    to_decimal, generate_id, now_iso, today_str, ensure_base_system_seed
)
from services.pg.uom_service import normalize_uom, convert_uom
from services.pg.account_resolver import resolve_exchange_rate, resolve_account_id
from services.pg.pg_customers import get_customers, add_customer, delete_customer
from services.pg.pg_customer_meta import get_customer_portal_metadata, get_customer_by_id
from services.pg.pg_customer_stats import get_customer_kpi_stats
from services.pg.pg_financial_sync import sync_customer_order_from_voucher, retroactive_financial_sync
from services.pg.pg_products import (
    get_products, add_product, delete_product,
    get_bom_models, save_bom_model, delete_bom_model, get_product_by_id,
    get_next_product_sku, get_product_categories, add_product_category
)
from services.pg.pg_inventory import (
    get_inventory, add_or_update_inventory,
    update_inventory_qty, adjust_inventory, delete_inventory
)
from services.pg.pg_warehouses import (
    get_warehouses, add_warehouse, update_warehouse, toggle_warehouse_status,
    delete_warehouse_if_empty, transfer_warehouse_stock,
    get_item_stock_by_warehouse, ensure_warehouses_schema
)
from services.pg.pg_warehouse_accounts import (
    sync_all_warehouses_accounts, create_or_link_warehouse_account
)
from services.pg.pg_warehouse_transfer_post import (
    reconcile_past_journal_lines_to_warehouses, post_warehouse_transfer_journal
)
from services.pg.pg_orders import get_orders, add_order, update_order, delete_order
from services.pg.pg_pos import is_pos_payload, process_pos_sale_atomic
from services.pg.pg_pos_exchange import exchange_pos_size_atomic
from services.pg.pg_pos_return import return_pos_order_atomic
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_ready_queries import get_pos_catalog, lookup_pos_barcode, get_pos_order_items
from services.pg.pg_order_stages import create_order_stages, resolve_product_stages, get_order_stages_by_order
from services.pg.pg_purchases import (
    get_purchases, get_purchase_by_id, add_purchase, update_purchase, delete_purchase,
    purge_purchases, cancel_purchase, reconcile_inventory_governance, return_purchase_items
)
from services.pg.pg_suppliers import get_suppliers, add_supplier, delete_supplier
from services.pg.pg_vouchers import (
    get_vouchers, add_voucher, delete_voucher, reverse_voucher, get_voucher_card_data
)
from services.pg.pg_expenses import (
    get_expenses, add_expense, delete_expense, approve_expense_atomic
)

from services.pg.pg_cost_centers import get_cost_centers
from services.pg.pg_account_code import suggest_account_code
from services.pg.pg_accounts import (
    get_accounts, add_account, delete_account,
    reset_clean_chart_of_accounts, get_currencies, update_exchange_rate
)
from services.pg.pg_journal import get_journal_entries, add_journal_entry, delete_journal_entry
from services.pg.pg_financial_reports import get_balance_sheet_pg, get_trial_balance_pg
from services.pg.pg_reconciliations import get_reconciliations_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_factory import (
    get_factory, update_factory, delete_factory_order,
    process_stock_inflow, reverse_stock_inflow,
    deliver_and_settle_order, reverse_order_delivery,
    get_factory_analytics, get_production_order_for_job_card,
    submit_tailor_stage_completion, reject_tailor_job_and_rework,
    approve_tailor_commission_and_qc, get_fitting_alterations,
    add_fitting_alteration, update_fitting_alteration_status,
    get_atelier_watchdog, scan_to_deliver_order,
    get_tailor_commissions, get_tailor_payout_summary,
    get_tailor_unpaid_pieces, get_tailor_payout_vouchers,
    post_tailor_payout_voucher
)
from services.pg.pg_payroll import (
    get_employees, add_employee, delete_employee,
    get_job_roles, add_job_role,
    add_advance, get_advances, get_payroll,
    update_payroll_record, calculate_payroll,
    add_payroll_batch, post_payroll,
    disburse_payroll_run_atomic,
    get_worker_piece_rate_logs,
    liquidate_worker_pieces_atomic
)
from services.pg.pg_piece_rates import accrue_piece_rate_to_wip
from services.pg.pg_quality import (
    get_quality_inspections, add_quality_inspection,
    get_quality_defects, add_quality_defect,
    get_quality_feedback, add_quality_feedback,
    get_quality_complaints, add_quality_complaint,
    get_quality_returns, add_quality_return,
    get_quality_actions, add_quality_action,
    get_quality_checkpoints, save_quality_checkpoint,
    get_quality_settings, save_quality_settings,
    ensure_quality_seed_data, get_quality_dashboard_pg,
    get_quality_summary, get_quality_intelligence,
    get_quality_evaluations, add_quality_evaluation
)
from services.pg.pg_auth import get_users_pg, sync_user_to_pg
from services.pg.pg_audit import (
    log_audit_event, get_audit_logs, add_audit_log,
    set_current_user_context, get_active_user_context, resolve_active_user_id
)
from services.pg.pg_sequences import (
    get_next_sequence_number, get_number_sequences, update_number_sequence, fetch_next_sequence,
    preview_next_sequence, preview_next_sequence_number
)
from services.pg.pg_backup import get_backup_status, create_backup_snapshot, restore_backup_data
from services.pg.pg_backup_service import (
    get_backups_list, get_backup_file_for_export, verify_and_restore_backup
)
from services.pg.pg_system import (
    get_system_settings, save_system_settings, clear_all_transactional_data
)
from services.pg.pg_dashboard import get_dashboard_stats
from services.pg.pg_customer_tracking import get_customer_order_tracking, confirm_customer_fitting
from services.pg.pg_measurement_studio import (
    ensure_measurement_studio_schema,
    save_measurement_session,
    get_measurement_session_by_order,
    get_recent_measurement_sessions,
    approve_measurement_session
)
from services.pg.pg_size_matrices import (
    get_size_matrices, save_size_matrix, delete_size_matrix
)
from services.pg.pg_material_custody import (
    get_material_custody, receive_material_custody, update_material_custody
)
from services.pg.pg_tailoring_engine import confirm_production_sizing
from services.pg.pg_bto_purchase import (
    record_bto_purchase, return_bto_leftover, issue_production_materials
)
from services.pg.pg_tailoring_reports import (
    get_order_profitability_report, promote_bespoke_to_catalog
)
from services.pg.dispatcher import dispatch_action
from services.pg.action_map import ACTION_HANDLERS

# Initialize base seed data safely on import
try:
    ensure_base_system_seed()
except Exception:
    pass
