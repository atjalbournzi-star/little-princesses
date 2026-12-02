# services/security/rbac.py
# Server-Side Role-Based Access Control (RBAC) & Sovereign Operations Guard
# Architectural Standards: Strictly < 220 lines per file

from functools import wraps
import threading
import time
from flask import request, g
from .error_translator import ForbiddenRoleError, UnauthorizedError
from .token_auth import verify_auth_token
from db_client import get_db_cursor

_USER_AUTH_CACHE_TTL_SEC = 15.0
_user_auth_cache = {}
_user_auth_cache_lock = threading.Lock()


def invalidate_user_auth_cache(user_id=None, username=None):
    """Clears cached active-user records on role or status mutation."""
    with _user_auth_cache_lock:
        if not user_id and not username:
            _user_auth_cache.clear()
            return
        uid = str(user_id or '').strip()
        uname = str(username or '').strip().lower()
        stale_keys = [
            k for k in _user_auth_cache
            if (uid and k[0] == uid) or (uname and k[1].lower() == uname)
        ]
        for k in stale_keys:
            _user_auth_cache.pop(k, None)

ROLE_MAP = {
    'admin': 'المدير العام',
    'accountant': 'محاسب',
    'workshop_manager': 'مدير ورشة',
    'data_entry': 'مدخل بيانات',
    'sales_rep': 'مندوب مبيعات',
    'tailor': 'خياط / فني تفصيل',
    'المدير العام': 'admin',
    'محاسب': 'accountant',
    'مديرة الورشة': 'workshop_manager',
    'مدير ورشة': 'workshop_manager',
    'كاشير ومبيعات': 'data_entry',
    'مدخل بيانات': 'data_entry',
    'مندوب مبيعات': 'sales_rep',
    'خياط': 'tailor'
}

def normalize_role(role_str):
    if not role_str:
        return 'data_entry'
    role_str = str(role_str).strip()
    if role_str in ('admin', 'accountant', 'workshop_manager', 'data_entry', 'sales_rep', 'tailor'):
        return role_str
    return ROLE_MAP.get(role_str, 'data_entry')

# Standard Sovereign Roles
ROLE_ADMIN = 'admin'
ROLE_ACCOUNTANT = 'accountant'
ROLE_WORKSHOP_MANAGER = 'workshop_manager'
ROLE_DATA_ENTRY = 'data_entry'
ROLE_SALES_REP = 'sales_rep'
ROLE_TAILOR = 'tailor'

ROLE_PERMISSIONS = {
    ROLE_ADMIN: [
        'dashboard', 'customers', 'customers:create', 'orders', 'orders:create',
        'products', 'factory', 'measurement', 'inventory', 'purchases',
        'accounts', 'vouchers', 'expenses', 'journal', 'reports',
        'marketing', 'hr', 'feedback', 'settings',
    ],
    ROLE_DATA_ENTRY: ['dashboard', 'customers', 'customers:create', 'orders', 'orders:create', 'measurement', 'marketing'],
    ROLE_SALES_REP: ['dashboard', 'customers', 'customers:create', 'orders', 'orders:create', 'measurement', 'marketing'],
    ROLE_ACCOUNTANT: ['dashboard', 'measurement', 'purchases', 'accounts', 'vouchers', 'expenses', 'journal', 'reports', 'settings'],
    ROLE_WORKSHOP_MANAGER: ['dashboard', 'products', 'factory', 'measurement', 'inventory', 'feedback'],
    ROLE_TAILOR: ['factory', 'measurement'],
}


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
    if not user_id and not username:
        return None

    cache_key = (user_id, username)
    now = time.monotonic()
    with _user_auth_cache_lock:
        cached_entry = _user_auth_cache.get(cache_key)
        if cached_entry and (now - cached_entry[0]) < _USER_AUTH_CACHE_TTL_SEC:
            return dict(cached_entry[1])

    try:
        with get_db_cursor(commit=False) as cur:
            if user_id and username:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active FROM public.users WHERE (id = %s OR username = %s) AND is_active = TRUE LIMIT 1;",
                    (user_id, username)
                )
            elif username:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active FROM public.users WHERE username = %s AND is_active = TRUE LIMIT 1;",
                    (username,)
                )
            else:
                cur.execute(
                    "SELECT id, username, role, full_name, is_active FROM public.users WHERE id = %s AND is_active = TRUE LIMIT 1;",
                    (user_id,)
                )
            row = cur.fetchone()
            if not row:
                return None
            u = dict(row)
            if not u.get('is_active'):
                return None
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

            if user_role == ROLE_ADMIN or user_role in normalized_allowed:
                return fn(*args, **kwargs)

            label = user.get('role_label') or user_role
            raise ForbiddenRoleError(f"عفواً، لا تملك صلاحية لتنفيذ هذه العملية السيادية (الدور الحالي: {label})")

        return wrapper
    return decorator
