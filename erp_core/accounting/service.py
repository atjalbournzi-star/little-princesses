# erp_core/accounting/service.py
# Isolated Accounting Domain Facade (Zero imports from operational modules)
# Architectural Standards: Strictly <= 220 lines per file

from services.pg.pg_accounts import (
    get_accounts, add_account, delete_account,
    reset_clean_chart_of_accounts, get_currencies, update_exchange_rate,
)
from services.pg.pg_journal import get_journal_entries, add_journal_entry, delete_journal_entry
from services.pg.pg_vouchers import (
    get_vouchers, add_voucher, delete_voucher, reverse_voucher, get_voucher_card_data,
)
from services.pg.pg_expenses import (
    get_expenses, add_expense, delete_expense, approve_expense_atomic,
)
from services.pg.pg_cost_centers import get_cost_centers
from services.pg.pg_financial_reports import get_balance_sheet_pg, get_trial_balance_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_reconciliations import get_reconciliations_pg
from .posting_contract import (
    post_journal_entry,
    resolve_account_id,
    resolve_exchange_rate,
    recalculate_group_balances,
    get_accounts_summary_pg,
)


class AccountingDomainService:
    """Authoritative facade for the Accounting bounded context."""

    get_accounts = staticmethod(get_accounts)
    add_account = staticmethod(add_account)
    delete_account = staticmethod(delete_account)
    reset_clean_chart_of_accounts = staticmethod(reset_clean_chart_of_accounts)
    get_accounts_summary = staticmethod(get_accounts_summary_pg)
    get_currencies = staticmethod(get_currencies)
    update_exchange_rate = staticmethod(update_exchange_rate)

    get_journal_entries = staticmethod(get_journal_entries)
    add_journal_entry = staticmethod(add_journal_entry)
    delete_journal_entry = staticmethod(delete_journal_entry)
    post_journal_entry = staticmethod(post_journal_entry)
    resolve_account_id = staticmethod(resolve_account_id)
    resolve_exchange_rate = staticmethod(resolve_exchange_rate)
    recalculate_group_balances = staticmethod(recalculate_group_balances)

    get_vouchers = staticmethod(get_vouchers)
    add_voucher = staticmethod(add_voucher)
    delete_voucher = staticmethod(delete_voucher)
    reverse_voucher = staticmethod(reverse_voucher)
    get_voucher_card_data = staticmethod(get_voucher_card_data)

    get_expenses = staticmethod(get_expenses)
    add_expense = staticmethod(add_expense)
    delete_expense = staticmethod(delete_expense)
    approve_expense_atomic = staticmethod(approve_expense_atomic)

    get_cost_centers = staticmethod(get_cost_centers)
    get_balance_sheet = staticmethod(get_balance_sheet_pg)
    get_trial_balance = staticmethod(get_trial_balance_pg)
    get_income_statement = staticmethod(get_income_statement_pg)
    get_reconciliations = staticmethod(get_reconciliations_pg)


accounting_domain = AccountingDomainService()
