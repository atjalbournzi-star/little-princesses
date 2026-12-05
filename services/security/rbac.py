# services/security/rbac.py
# Server-Side Role-Based Access Control (RBAC) & Sovereign Operations Guard
# Architectural Standards: Strictly < 220 lines per file

from functools import wraps
import threading
import time
from flask import request, g
from .error_translator import ForbiddenRoleError, UnauthorizedError
from .token_auth import verify_auth_token
from .tenant_context import DEFAULT_TENANT_ID, is_valid_tenant_id
from db_client import get_db_cursor
from services.contracts_loader import (
    get_contract_roles, get_role_values, get_module_permissions, get_role_permissions_map,
)

_USER_AUTH_CACHE_TTL_SEC = 15.0
_user_auth_cache = {}
_user_auth_cache_lock = threading.Lock()


def invalidate_user_auth_cache(user_id=None, username=None, tenant_id=None):
    """Clears cached active-user records on role or status mutation."""
    with _user_auth_cache_lock:
        if not user_id and not username and not tenant_id:
            _user_auth_cache.clear()
            return
        tid = str(tenant_id or '').strip()
        uid = str(user_id or '').strip()
        uname = str(username or '').strip().lower()
        stale_keys = [
            k for k in _user_auth_cache
            if (not tid or k[0] == tid) and ((uid and k[1] == uid) or (uname and k[2].lower() == uname) or (tid and not uid and not uname))
        ]
        for k in stale_keys:
            _user_auth_cache.pop(k, None)


# Standard Sovereign Roles (SSOT from shared/contracts/erp_contracts.json)
_CONTRACT_ROLES = get_contract_roles()
ROLE_PLATFORM_SUPER_ADMIN = _CONTRACT_ROLES['PLATFORM_SUPER_ADMIN']
ROLE_ADMIN = _CONTRACT_ROLES['ADMIN']
ROLE_ACCOUNTANT = _CONTRACT_ROLES['ACCOUNTANT']
ROLE_WORKSHOP_MANAGER = _CONTRACT_ROLES['WORKSHOP_MANAGER']
ROLE_DATA_ENTRY = _CONTRACT_ROLES['DATA_ENTRY']
ROLE_SALES_REP = _CONTRACT_ROLES['SALES_REP']
ROLE_TAILOR = _CONTRACT_ROLES['TAILOR']
_VALID_ROLES = frozenset(get_role_values())

# Reusable Role Groups for Concise Blueprint Enforcement
ROLES_ALL = (ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER, ROLE_DATA_ENTRY, ROLE_SALES_REP, ROLE_TAILOR)
ROLES_STAFF = (ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER, ROLE_DATA_ENTRY, ROLE_SALES_REP)
ROLES_FINANCE = (ROLE_ADMIN, ROLE_ACCOUNTANT)
ROLES_SALES = (ROLE_ADMIN, ROLE_DATA_ENTRY, ROLE_SALES_REP)
ROLES_SALES_FIN = (ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_DATA_ENTRY, ROLE_SALES_REP)
ROLES_WORKSHOP = (ROLE_ADMIN, ROLE_WORKSHOP_MANAGER)
ROLES_WORKSHOP_TAILOR = (ROLE_ADMIN, ROLE_WORKSHOP_MANAGER, ROLE_TAILOR)
ROLES_OPS = (ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)

ROLE_MAP = {
    ROLE_PLATFORM_SUPER_ADMIN: 'مدير المنصة',
    'مدير المنصة': ROLE_PLATFORM_SUPER_ADMIN,
    ROLE_ADMIN: 'المدير العام',
    ROLE_ACCOUNTANT: 'محاسب',
    ROLE_WORKSHOP_MANAGER: 'مدير ورشة',
    ROLE_DATA_ENTRY: 'مدخل بيانات',
    ROLE_SALES_REP: 'مندوب مبيعات',
    ROLE_TAILOR: 'خياط / فني تفصيل',
    'المدير العام': ROLE_ADMIN,
    'محاسب': ROLE_ACCOUNTANT,
    'مديرة الورشة': ROLE_WORKSHOP_MANAGER,
    'مدير ورشة': ROLE_WORKSHOP_MANAGER,
    'كاشير ومبيعات': ROLE_DATA_ENTRY,
    'مدخل بيانات': ROLE_DATA_ENTRY,
    'مندوب مبيعات': ROLE_SALES_REP,
    'خياط': ROLE_TAILOR,
    'خياط / فني تفصيل': ROLE_TAILOR,
}


def normalize_role(role_str):
    if not role_str:
        return ROLE_DATA_ENTRY
    role_str = str(role_str).strip()
    if role_str in _VALID_ROLES:
        return role_str
    return ROLE_MAP.get(role_str, ROLE_DATA_ENTRY)


MODULE_PERMISSIONS = get_module_permissions()
ROLE_PERMISSIONS = get_role_permissions_map()


def get_role_permissions(role_str):
    norm = normalize_role(role_str)
    return list(ROLE_PERMISSIONS.get(norm, []))


def resolve_request_user(req=None):
    """
    Extracts and cryptographically verifies the authenticated user from
    the signed Authorization Bearer token against PostgreSQL public.users.
    Returns None if token is missing, invalid, expired, or user is inactive.
    """
    if req is None:
        req = request

    cached = getattr(req, 'active_user', None)
    if isinstance(cached, dict) and cached.get('id') and cached.get('is_active'):
        return cached

    auth_header = (req.headers.get('Authorization') or '').strip()
    if not auth_header.startswith('Bearer '):
        return None

    token_str = auth_header.split(' ', 1)[1].strip()
    payload = verify_auth_token(token_str)
    if not payload:
        return None

    user_id = str(payload.get('uid') or '').strip()
    username = str(payload.get('u') or '').strip()
    tid = str(payload.get('tid') or '').strip()
    if token_str.count('.') == 2:
        if not is_valid_tenant_id(tid):
            return None
    else:
        tid = tid if is_valid_tenant_id(tid) else DEFAULT_TENANT_ID
    if not user_id and not username:
        return None

    cache_key = (tid, user_id, username)
    now = time.monotonic()
    with _user_auth_cache_lock:
        cached_entry = _user_auth_cache.get(cache_key)
        if cached_entry and (now - cached_entry[0]) < _USER_AUTH_CACHE_TTL_SEC:
            return dict(cached_entry[1])

    try:
        with get_db_cursor(commit=False, tenant_id=tid) as cur:
            if user_id and username:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active, tenant_id FROM public.users WHERE (id = %s OR username = %s) AND is_active = TRUE LIMIT 1;",
                    (user_id, username)
                )
            elif username:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active, tenant_id FROM public.users WHERE username = %s AND is_active = TRUE LIMIT 1;",
                    (username,)
                )
            else:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active, tenant_id FROM public.users WHERE id = %s AND is_active = TRUE LIMIT 1;",
                    (user_id,)
                )
            row = cur.fetchone()
            if not row:
                return None
            u = dict(row)
            if not u.get('is_active'):
                return None
            u['tenant_id'] = str(u.get('tenant_id') or tid).strip()
            u['role'] = normalize_role(u.get('role'))
            u['role_label'] = ROLE_MAP.get(u['role'], u['role'])
            u['permissions'] = get_role_permissions(u['role'])
            with _user_auth_cache_lock:
                _user_auth_cache[cache_key] = (time.monotonic(), dict(u))
            return u
    except Exception:
        return None


def require_roles(*allowed_roles):
    """
    Decorator enforcing server-side authentication & RBAC for sensitive operations.
    Admin / Owner role always retains full access to sovereign operations.
    """
    normalized_allowed = [normalize_role(r) for r in allowed_roles]
    strict_super = len(normalized_allowed) == 1 and normalized_allowed[0] == ROLE_PLATFORM_SUPER_ADMIN

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = resolve_request_user(request)
            if not user:
                raise UnauthorizedError("يرجى تسجيل الدخول أولاً للوصول إلى هذه الخدمة")

            user_role = normalize_role(user.get('role'))
            request.active_user = user
            g.user = user
            g.user_id = user.get('id')
            g.tenant_id = user.get('tenant_id')

            if user_role == ROLE_PLATFORM_SUPER_ADMIN or user_role in normalized_allowed or (user_role == ROLE_ADMIN and not strict_super):
                return fn(*args, **kwargs)

            label = user.get('role_label') or user_role
            raise ForbiddenRoleError(f"عفواً، لا تملك صلاحية لتنفيذ هذه العملية السيادية (الدور الحالي: {label})")

        return wrapper
    return decorator


require_platform_super_admin = require_roles(ROLE_PLATFORM_SUPER_ADMIN)
