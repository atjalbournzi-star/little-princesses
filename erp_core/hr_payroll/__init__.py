# erp_core/hr_payroll/__init__.py
# Isolated HR, Employees, Job Roles, Advances, Payroll, and Piece Rates Domain

from .service import HRPayrollDomainService, hr_payroll_domain

__all__ = ['HRPayrollDomainService', 'hr_payroll_domain']
