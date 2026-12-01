# erp_core/hr_payroll/service.py
# Isolated HR & Payroll Domain Service (Delegates payroll/advance journals to AccountingPostingContract)
# Architectural Standards: Strictly <= 220 lines per file

from erp_core.accounting.posting_contract import post_journal_entry, resolve_account_id
from services.pg.pg_payroll import (
    get_employees, add_employee, delete_employee,
    get_job_roles, add_job_role,
    add_advance, get_advances, get_payroll,
    update_payroll_record, calculate_payroll,
    add_payroll_batch, post_payroll,
    disburse_payroll_run_atomic,
    get_worker_piece_rate_logs,
    liquidate_worker_pieces_atomic,
)
from services.pg.pg_piece_rates import accrue_piece_rate_to_wip


class HRPayrollDomainService:
    """Authoritative facade for HR, Employees, Advances, Payroll, and Piece Rates."""

    post_journal_entry = staticmethod(post_journal_entry)
    resolve_account_id = staticmethod(resolve_account_id)

    get_employees = staticmethod(get_employees)
    add_employee = staticmethod(add_employee)
    delete_employee = staticmethod(delete_employee)
    get_job_roles = staticmethod(get_job_roles)
    add_job_role = staticmethod(add_job_role)

    add_advance = staticmethod(add_advance)
    get_advances = staticmethod(get_advances)
    get_payroll = staticmethod(get_payroll)
    update_payroll_record = staticmethod(update_payroll_record)
    calculate_payroll = staticmethod(calculate_payroll)
    add_payroll_batch = staticmethod(add_payroll_batch)
    post_payroll = staticmethod(post_payroll)
    disburse_payroll_run_atomic = staticmethod(disburse_payroll_run_atomic)

    get_worker_piece_rate_logs = staticmethod(get_worker_piece_rate_logs)
    liquidate_worker_pieces_atomic = staticmethod(liquidate_worker_pieces_atomic)
    accrue_piece_rate_to_wip = staticmethod(accrue_piece_rate_to_wip)


hr_payroll_domain = HRPayrollDomainService()
