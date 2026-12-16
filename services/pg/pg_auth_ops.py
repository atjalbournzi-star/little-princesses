# services/pg/pg_auth_ops.py
# Transactional User Authentication & Deactivation Persistence (Zero SQL in routes/)

from .db_pool import get_db_cursor
from .pg_audit import log_audit_event
from .domain_predicates import is_primary_admin_user
from services.security.tenant_context import DEFAULT_TENANT_ID
from services.security.token_auth import generate_mfa_challenge_token


def resolve_active_tenant(tenant_ref=None):
    """Pre-auth read-only lookup resolving tenant id/subdomain against public.tenants."""
    ref = str(tenant_ref or '').strip() or DEFAULT_TENANT_ID
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute(
            "SELECT id, name, subdomain, plan, currency, status, is_active "
            "FROM public.tenants "
            "WHERE (id = %s OR LOWER(subdomain) = LOWER(%s)) "
            "  AND COALESCE(is_active, TRUE) = TRUE "
            "  AND LOWER(COALESCE(status, 'active')) = 'active' LIMIT 1;",
            (ref, ref),
        )
        row = cur.fetchone()
        return dict(row) if row else None


def authenticate_user_tx(username, password, ip_addr, *, verify_fn, is_legacy_fn, hash_fn, enrich_fn, tenant_ref=None):
    """Verifies user credentials inside tenant RLS transaction and signs tenant_id into JWT."""
    tenant = resolve_active_tenant(tenant_ref)
    if not tenant:
        return 401, {'success': False, 'message': 'رمز الشركة غير صحيح أو غير نشط'}
    tid = str(tenant['id']).strip()
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            "SELECT id, username, password_hash, role, full_name, is_active, tenant_id, COALESCE(mfa_enabled, FALSE) AS mfa_enabled, COALESCE(token_version, 1) AS token_version "
            "FROM public.users WHERE LOWER(username) = LOWER(%s) LIMIT 1;",
            (username,),
        )
        row = cur.fetchone()
        if not row:
            log_audit_event('AUTH', username, 'LOGIN_FAILED', details='محاولة دخول باسم مستخدم غير مسجل', ip_address=ip_addr, cur=cur)
            return 401, {'success': False, 'message': 'بيانات الدخول غير صحيحة'}

        user_dict = dict(row)
        if not user_dict.get('is_active'):
            log_audit_event('AUTH', user_dict['id'], 'LOGIN_BLOCKED', details='محاولة دخول لحساب معطّل', ip_address=ip_addr, cur=cur)
            return 403, {'success': False, 'message': 'هذا الحساب معطّل، يرجى مراجعة المدير العام'}

        stored_hash = user_dict.get('password_hash') or ''
        if not verify_fn(password, stored_hash):
            log_audit_event('AUTH', user_dict['id'], 'LOGIN_FAILED', details='كلمة مرور غير صحيحة', ip_address=ip_addr, cur=cur)
            return 401, {'success': False, 'message': 'بيانات الدخول غير صحيحة'}

        if is_legacy_fn(stored_hash):
            upgraded = hash_fn(password)
            cur.execute("UPDATE public.users SET password_hash = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (upgraded, user_dict['id']))

        user_dict.pop('password_hash', None)
        user_dict['tenant_id'] = str(user_dict.get('tenant_id') or tid).strip()
        user_dict['tenant_subdomain'] = tenant.get('subdomain') or ''
        if user_dict.get('mfa_enabled'):
            mfa_tok = generate_mfa_challenge_token(user_dict)
            log_audit_event('AUTH', user_dict['id'], 'MFA_CHALLENGE', user_id=user_dict['id'], ip_address=ip_addr, details=f"MFA challenge issued for {user_dict['username']}", cur=cur)
            return 200, {'success': True, 'mfa_required': True, 'mfa_token': mfa_tok, 'message': 'يرجى إدخال رمز المصادقة الثنائية لإكمال تسجيل الدخول'}
        user_dict, token = enrich_fn(user_dict)
        log_audit_event('AUTH', user_dict['id'], 'LOGIN_SUCCESS', user_id=user_dict['id'], ip_address=ip_addr, details=f"تسجيل دخول ناجح للمستخدم {user_dict['username']}", cur=cur)
        return 200, {
            'success': True,
            'message': f'مرحباً بك {user_dict["full_name"] or user_dict["username"]} \U0001f451',
            'user': user_dict,
            'token': token,
        }


def deactivate_user_tx(user_id, actor_id=None):
    """Soft-deactivates a non-admin user account while preserving audit trail."""
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, username FROM public.users WHERE id = %s LIMIT 1;", (str(user_id),))
        row = cur.fetchone()
        if not row:
            return 404, {'success': False, 'message': 'المستخدم غير موجود'}, None
        if is_primary_admin_user(row):
            return 400, {'success': False, 'message': 'لا يمكن تعطيل حساب المدير العام الرئيسي (admin)'}, None
        cur.execute("UPDATE public.users SET is_active = FALSE, token_version = COALESCE(token_version, 1) + 1, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (row['id'],))
        log_audit_event('USERS', row['id'], 'DEACTIVATE', user_id=actor_id, details=f"تعطيل حساب المستخدم {row['username']}", cur=cur)
        return 200, {'success': True, 'message': 'تم تعطيل حساب المستخدم بنجاح مع الحفاظ على سجل التدقيق'}, dict(row)
