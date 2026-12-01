# erp_core/__init__.py
# Little Princesses ERP - Modular Monolith Core (6 Isolated Domains)
# Strict Acyclic DAG: identity & accounting NEVER import from operational modules.

DOMAINS = (
    'identity',
    'accounting',
    'sales_crm',
    'atelier',
    'supply_chain',
    'hr_payroll',
)

FOUNDATION_DOMAINS = ('identity', 'accounting')
OPERATIONAL_DOMAINS = ('sales_crm', 'atelier', 'supply_chain', 'hr_payroll')
