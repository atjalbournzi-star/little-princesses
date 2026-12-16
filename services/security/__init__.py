# services/security/__init__.py
# Master Security & Protection Layer 2 Facade
# Architectural Standards: Strictly < 220 lines per file

from .error_translator import (
    FiscalPeriodLockedError,
    IdempotencyConflictError,
    ForbiddenRoleError,
    UnauthorizedError,
    WorkflowGuardError,
    translate_shield_error,
    register_shield_error_handlers
)
from .token_auth import (
    generate_auth_token,
    verify_auth_token,
    generate_service_token,
    verify_service_token,
    get_jwks_document,
)
from .period_lock import (
    assert_period_open,
    get_fiscal_periods,
    toggle_fiscal_period
)
from .rbac import (
    require_roles,
    require_platform_super_admin,
    ROLE_PLATFORM_SUPER_ADMIN,
    resolve_request_user,
    ROLE_ADMIN,
    ROLE_ACCOUNTANT,
    ROLE_WORKSHOP_MANAGER,
    ROLE_DATA_ENTRY,
    ROLE_SALES_REP,
    ROLE_TAILOR,
    ROLES_ALL,
    ROLES_STAFF,
    ROLES_FINANCE,
    ROLES_SALES,
    ROLES_SALES_FIN,
    ROLES_WORKSHOP,
    ROLES_WORKSHOP_TAILOR,
    ROLES_OPS,
)
from .idempotency import idempotent_op
from .input_validator import validate_phone, normalize_digits, sanitize_spreadsheet_cell, sanitize_spreadsheet_row
from .cash_guard import assert_sufficient_cash_balance
from .rate_limiter import check_login_rate_limit, record_login_failure, reset_login_rate_limit, clear_all_rate_limits
from .distributed_rate_limit import init_distributed_rate_limiter, check_distributed_rate_limit, purge_expired_rate_limits

__all__ = [
    "FiscalPeriodLockedError",
    "IdempotencyConflictError",
    "ForbiddenRoleError",
    "UnauthorizedError",
    "WorkflowGuardError",
    "generate_auth_token",
    "verify_auth_token",
    "translate_shield_error",
    "register_shield_error_handlers",
    "assert_period_open",
    "get_fiscal_periods",
    "toggle_fiscal_period",
    "require_roles",
    "require_platform_super_admin",
    "ROLE_PLATFORM_SUPER_ADMIN",
    "resolve_request_user",
    "ROLE_ADMIN",
    "ROLE_ACCOUNTANT",
    "ROLE_WORKSHOP_MANAGER",
    "ROLE_DATA_ENTRY",
    "ROLE_SALES_REP",
    "ROLE_TAILOR",
    "ROLES_ALL",
    "ROLES_STAFF",
    "ROLES_FINANCE",
    "ROLES_SALES",
    "ROLES_SALES_FIN",
    "ROLES_WORKSHOP",
    "ROLES_WORKSHOP_TAILOR",
    "ROLES_OPS",
    "idempotent_op",
    "validate_phone",
    "normalize_digits",
    "sanitize_spreadsheet_cell",
    "sanitize_spreadsheet_row",
    "assert_sufficient_cash_balance",
    "check_login_rate_limit",
    "record_login_failure",
    "reset_login_rate_limit",
    "clear_all_rate_limits",
    "init_distributed_rate_limiter",
    "check_distributed_rate_limit",
    "purge_expired_rate_limits",
]
