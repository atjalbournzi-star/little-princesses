# erp_core/accounting/__init__.py
# Isolated Financial Core Domain (Strict DAG Foundation)

from .posting_contract import (
    post_journal_entry,
    resolve_account_id,
    resolve_exchange_rate,
    recalculate_group_balances,
    get_accounts_summary_pg,
)
from .service import AccountingDomainService, accounting_domain

__all__ = [
    'post_journal_entry',
    'resolve_account_id',
    'resolve_exchange_rate',
    'recalculate_group_balances',
    'get_accounts_summary_pg',
    'AccountingDomainService',
    'accounting_domain',
]
