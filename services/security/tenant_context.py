# services/security/tenant_context.py
# Zero-Trust Multi-Tenant Request Context & Transactional PostgreSQL RLS Enforcer
# Architectural Standards: Strictly <= 220 lines per file

from contextlib import contextmanager
from contextvars import ContextVar
import os
import re
from flask import g, has_request_context

DEFAULT_TENANT_ID = (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip() or 'TENANT-01'
_TENANT_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
_TENANT_CTX = ContextVar('lp_active_tenant_id', default=None)
_PG_DURATION_RE = re.compile(r'^\d{1,5}(?:ms|s|min)$')
_RAW_LOCK_TO = (os.environ.get('DB_LOCK_TIMEOUT') or '10s').strip()
_RAW_IDLE_TO = (os.environ.get('DB_IDLE_IN_TX_TIMEOUT') or '60s').strip()
DB_LOCK_TIMEOUT = _RAW_LOCK_TO if _PG_DURATION_RE.match(_RAW_LOCK_TO) else '10s'
DB_IDLE_IN_TX_TIMEOUT = _RAW_IDLE_TO if _PG_DURATION_RE.match(_RAW_IDLE_TO) else '60s'


def is_valid_tenant_id(value) -> bool:
    """Validates canonical tenant_id format and rejects legacy 'default' sentinel."""
    tid = str(value or '').strip()
    if not tid or tid.lower() == 'default':
        return False
    return bool(_TENANT_ID_RE.match(tid))


def get_current_tenant_id(explicit=None, allow_default_outside_request: bool = True) -> str:
    """
    Resolves active tenant_id with strict Zero-Trust semantics:
    1. Explicit caller override (e.g. verified token lookup or background worker)
    2. ContextVar scope (for tests/workers)
    3. Flask g.tenant_id (populated ONLY from verified RS256 JWT; empty => Fail-Closed)
    4. DEFAULT_TENANT_ID ONLY outside HTTP request context (CLI/audit suites/startup seed)
    """
    if explicit is not None:
        return str(explicit).strip()
    scoped = _TENANT_CTX.get()
    if scoped is not None:
        return str(scoped).strip()
    if has_request_context():
        return str(getattr(g, 'tenant_id', None) or '').strip()
    if allow_default_outside_request:
        return DEFAULT_TENANT_ID
    return ''


@contextmanager
def tenant_scope(tenant_id: str):
    """Temporarily binds an explicit tenant_id in the current execution context."""
    tok = _TENANT_CTX.set(str(tenant_id or '').strip())
    try:
        yield
    finally:
        _TENANT_CTX.reset(tok)


def apply_tenant_rls(cur, tenant_id=None, system_bypass: bool = False) -> str:
    """
    Enforces PostgreSQL Row-Level Security inside the current transaction in ONE round trip:
    SET LOCAL ROLE lp_app_tenant + set_config('app.current_tenant_id', ..., true).
    Transaction-local settings reset automatically on COMMIT/ROLLBACK for pool safety.
    """
    if system_bypass:
        return ''
    tid = get_current_tenant_id(explicit=tenant_id)
    cur.execute(
        "SET LOCAL ROLE lp_app_tenant; "
        "SELECT set_config('app.current_tenant_id', %s, true), "
        "set_config('lock_timeout', %s, true), "
        "set_config('idle_in_transaction_session_timeout', %s, true), "
        "set_config('search_path', 'public, pg_temp', true);",
        (tid, DB_LOCK_TIMEOUT, DB_IDLE_IN_TX_TIMEOUT),
    )
    return tid
