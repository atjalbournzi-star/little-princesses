# erp_core/atelier/service.py
# Isolated Atelier & Production Domain Service
# Architectural Standards: Strictly <= 220 lines per file

from erp_core.accounting.posting_contract import post_journal_entry, resolve_account_id
from erp_core.shared.object_storage import upload_base64_image, resolve_media_url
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
    post_tailor_payout_voucher,
)
from services.pg.pg_order_stages import (
    create_order_stages, resolve_product_stages, get_order_stages_by_order,
)
from services.pg.pg_quality import (
    get_quality_inspections, add_quality_inspection,
    get_quality_defects, add_quality_defect,
    get_quality_feedback, add_quality_feedback,
    get_quality_complaints, add_quality_complaint,
    get_quality_returns, add_quality_return,
    get_quality_actions, add_quality_action,
    get_quality_checkpoints, save_quality_checkpoint,
    get_quality_settings, save_quality_settings,
    get_quality_dashboard_pg, get_quality_summary, get_quality_intelligence,
)
from services.pg.pg_material_custody import (
    get_material_custody, receive_material_custody, update_material_custody,
)
from services.pg.pg_size_matrices import (
    get_size_matrices, save_size_matrix, delete_size_matrix,
)
from services.pg.pg_tailoring_engine import confirm_production_sizing
from services.pg.pg_tailoring_reports import (
    get_order_profitability_report, promote_bespoke_to_catalog,
)


class AtelierDomainService:
    """Authoritative facade for Atelier Production, QC, CMT Custody, and Tailoring."""

    post_journal_entry = staticmethod(post_journal_entry)
    resolve_account_id = staticmethod(resolve_account_id)
    upload_media = staticmethod(upload_base64_image)
    resolve_media_url = staticmethod(resolve_media_url)

    get_factory = staticmethod(get_factory)
    update_factory = staticmethod(update_factory)
    delete_factory_order = staticmethod(delete_factory_order)
    process_stock_inflow = staticmethod(process_stock_inflow)
    reverse_stock_inflow = staticmethod(reverse_stock_inflow)
    deliver_and_settle_order = staticmethod(deliver_and_settle_order)
    reverse_order_delivery = staticmethod(reverse_order_delivery)
    get_factory_analytics = staticmethod(get_factory_analytics)
    get_production_order_for_job_card = staticmethod(get_production_order_for_job_card)
    submit_tailor_stage_completion = staticmethod(submit_tailor_stage_completion)
    reject_tailor_job_and_rework = staticmethod(reject_tailor_job_and_rework)
    approve_tailor_commission_and_qc = staticmethod(approve_tailor_commission_and_qc)
    get_fitting_alterations = staticmethod(get_fitting_alterations)
    add_fitting_alteration = staticmethod(add_fitting_alteration)
    update_fitting_alteration_status = staticmethod(update_fitting_alteration_status)
    get_atelier_watchdog = staticmethod(get_atelier_watchdog)
    scan_to_deliver_order = staticmethod(scan_to_deliver_order)
    get_tailor_commissions = staticmethod(get_tailor_commissions)
    get_tailor_payout_summary = staticmethod(get_tailor_payout_summary)
    get_tailor_unpaid_pieces = staticmethod(get_tailor_unpaid_pieces)
    get_tailor_payout_vouchers = staticmethod(get_tailor_payout_vouchers)
    post_tailor_payout_voucher = staticmethod(post_tailor_payout_voucher)

    create_order_stages = staticmethod(create_order_stages)
    resolve_product_stages = staticmethod(resolve_product_stages)
    get_order_stages_by_order = staticmethod(get_order_stages_by_order)

    get_quality_inspections = staticmethod(get_quality_inspections)
    add_quality_inspection = staticmethod(add_quality_inspection)
    get_quality_defects = staticmethod(get_quality_defects)
    add_quality_defect = staticmethod(add_quality_defect)
    get_quality_feedback = staticmethod(get_quality_feedback)
    add_quality_feedback = staticmethod(add_quality_feedback)
    get_quality_complaints = staticmethod(get_quality_complaints)
    add_quality_complaint = staticmethod(add_quality_complaint)
    get_quality_returns = staticmethod(get_quality_returns)
    add_quality_return = staticmethod(add_quality_return)
    get_quality_actions = staticmethod(get_quality_actions)
    add_quality_action = staticmethod(add_quality_action)
    get_quality_checkpoints = staticmethod(get_quality_checkpoints)
    save_quality_checkpoint = staticmethod(save_quality_checkpoint)
    get_quality_settings = staticmethod(get_quality_settings)
    save_quality_settings = staticmethod(save_quality_settings)
    get_quality_dashboard = staticmethod(get_quality_dashboard_pg)
    get_quality_summary = staticmethod(get_quality_summary)
    get_quality_intelligence = staticmethod(get_quality_intelligence)

    get_material_custody = staticmethod(get_material_custody)
    receive_material_custody = staticmethod(receive_material_custody)
    update_material_custody = staticmethod(update_material_custody)

    get_size_matrices = staticmethod(get_size_matrices)
    save_size_matrix = staticmethod(save_size_matrix)
    delete_size_matrix = staticmethod(delete_size_matrix)

    confirm_production_sizing = staticmethod(confirm_production_sizing)
    get_order_profitability_report = staticmethod(get_order_profitability_report)
    promote_bespoke_to_catalog = staticmethod(promote_bespoke_to_catalog)


atelier_domain = AtelierDomainService()
