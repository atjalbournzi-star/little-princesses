# routes/auth_bp.py
# Authentication & User Management Flask Blueprint
# Architectural Standards: Strictly < 220 lines per file

from flask import Blueprint, request, jsonify
from services.pg.pg_auth_ops import authenticate_user_tx, deactivate_user_tx
from services.pg.pg_mfa_service import verify_mfa_challenge_for_user
from services.security.token_auth import verify_mfa_challenge_token
from routes.http_utils import api_error as _err
from domains.auth.db_init import verify_password, hash_password, is_legacy_password_hash
from services.security import (
    generate_auth_token,
    get_jwks_document,
    resolve_request_user,
    require_roles,
    ROLE_ADMIN, ROLE_PLATFORM_SUPER_ADMIN,
    translate_shield_error,
    check_login_rate_limit,
    record_login_failure,
    reset_login_rate_limit,
)
from services.security.rbac import ROLE_MAP, normalize_role, get_role_permissions, invalidate_user_auth_cache
from services.pg.pg_audit import log_audit_event
import pg_service

auth_bp = Blueprint('auth_bp', __name__)


@auth_bp.route('/api/v1/auth/.well-known/jwks.json', methods=['GET'])
@auth_bp.route('/api/auth/.well-known/jwks.json', methods=['GET'])
def jwks_well_known():
    """Publishes RSA public keys (JWKS) so satellite services verify RS256 JWTs locally."""
    return jsonify(get_jwks_document()), 200


@auth_bp.route('/api/auth/login', methods=['POST'])
@auth_bp.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get('username') or '').strip()
    password = str(data.get('password') or '').strip()
    tenant_ref = str(data.get('tenant_slug') or data.get('subdomain') or data.get('tenant_code') or data.get('tenant_id') or '').strip() or None
    ip_addr = request.remote_addr or '127.0.0.1'

    if not username or not password:
        return jsonify({'success': False, 'message': 'يرجى إدخال اسم المستخدم وكلمة المرور'}), 400

    allowed, retry_after = check_login_rate_limit(ip_addr, username)
    if not allowed:
        msg = 'تم تجاوز الحد الأقصى لمحاولات تسجيل الدخول، يرجى المحاولة لاحقاً'
        resp = jsonify({'success': False, 'error': msg, 'message': msg, 'retry_after': retry_after})
        resp.headers['Retry-After'] = str(retry_after)
        return resp, 429

    def _enrich_user(u):
        u['role'] = normalize_role(u.get('role'))
        u['role_label'] = ROLE_MAP.get(u['role'], u['role'])
        u['permissions'] = get_role_permissions(u['role'])
        return u, generate_auth_token(u)

    try:
        code, body = authenticate_user_tx(
            username, password, ip_addr,
            verify_fn=verify_password, is_legacy_fn=is_legacy_password_hash,
            hash_fn=hash_password, enrich_fn=_enrich_user, tenant_ref=tenant_ref,
        )
        if code == 200:
            reset_login_rate_limit(ip_addr, username)
        elif code in (401, 403):
            lock_sec = record_login_failure(ip_addr, username)
            if lock_sec:
                msg = 'تم قفل محاولات الدخول مؤقتاً بسبب تكرار المحاولات الخاطئة'
                resp = jsonify({'success': False, 'error': msg, 'message': msg, 'retry_after': lock_sec})
                resp.headers['Retry-After'] = str(lock_sec)
                return resp, 429
        return jsonify(body), code
    except Exception as e:
        return _err(e)


@auth_bp.route('/api/auth/mfa/verify', methods=['POST'])
def verify_mfa_login():
    data = request.get_json(silent=True) or {}
    mfa_tok = str(data.get('mfa_token') or '').strip()
    totp_code = str(data.get('code') or data.get('totp_code') or '').strip() or None
    backup_code = str(data.get('backup_code') or '').strip() or None
    ip_addr = request.remote_addr or '127.0.0.1'
    claims = verify_mfa_challenge_token(mfa_tok)
    if not claims:
        return jsonify({'success': False, 'message': 'رمز جلسة المصادقة الثنائية غير صالح أو منتهي الصلاحية'}), 401
    uname = str(claims.get('u') or claims.get('uid') or '')
    allowed, retry_after = check_login_rate_limit(ip_addr, f'mfa:{uname}')
    if not allowed:
        resp = jsonify({'success': False, 'message': 'تم تجاوز محاولات المصادقة الثنائية، يرجى المحاولة لاحقاً', 'retry_after': retry_after})
        resp.headers['Retry-After'] = str(retry_after)
        return resp, 429
    ok, msg, user_dict = verify_mfa_challenge_for_user(
        claims.get('uid'), claims.get('tid'), totp_code=totp_code, backup_code=backup_code,
        expected_token_version=claims.get('ver'), ip_addr=ip_addr,
    )
    if not ok:
        record_login_failure(ip_addr, f'mfa:{uname}')
        return jsonify({'success': False, 'message': msg}), 401
    reset_login_rate_limit(ip_addr, f'mfa:{uname}')
    user_dict['role'] = normalize_role(user_dict.get('role'))
    user_dict['role_label'] = ROLE_MAP.get(user_dict['role'], user_dict['role'])
    user_dict['permissions'] = get_role_permissions(user_dict['role'])
    return jsonify({'success': True, 'user': user_dict, 'token': generate_auth_token(user_dict)}), 200


@auth_bp.route('/api/auth/me', methods=['GET'])
def get_current_user():
    user = resolve_request_user(request)
    if not user:
        return jsonify({'success': False, 'error': 'غير مصرح، يرجى تسجيل الدخول', 'message': 'غير مصرح، يرجى تسجيل الدخول'}), 401
    auth_hdr = (request.headers.get('Authorization') or '').strip()
    raw_tok = auth_hdr.split(' ', 1)[1].strip() if auth_hdr.startswith('Bearer ') else ''
    payload = {'success': True, 'user': user}
    if raw_tok and raw_tok.count('.') != 2:
        payload['token'] = generate_auth_token(user)
    return jsonify(payload), 200


@auth_bp.route('/api/users', methods=['GET'])
@auth_bp.route('/api/users/list', methods=['GET'])
@require_roles(ROLE_ADMIN)
def list_users():
    try:
        users = pg_service.get_users_pg() or []
        for u in users:
            u['role'] = normalize_role(u.get('role'))
            u['role_label'] = ROLE_MAP.get(u['role'], u['role'])
        return jsonify({'success': True, 'data': users, 'users': users}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@auth_bp.route('/api/users/save', methods=['POST'])
@auth_bp.route('/api/users', methods=['POST'])
@require_roles(ROLE_ADMIN)
def save_user():
    data = request.get_json(silent=True) or {}
    user_id = str(data.get('id') or '').strip() or None
    username = str(data.get('username') or '').strip().lower()
    password = str(data.get('password') or '').strip()
    role = normalize_role(data.get('role') or 'data_entry')
    if not role:
        return jsonify({'success': False, 'message': 'الدور الوظيفي غير صالح'}), 400
    full_name = str(data.get('full_name') or username).strip()
    is_active = data.get('is_active', True) in (1, True, '1', 'true', 'True')

    if not username:
        return jsonify({'success': False, 'message': 'اسم المستخدم مطلوب'}), 400
    actor_role = normalize_role((getattr(request, 'active_user', {}) or {}).get('role'))
    if role == ROLE_PLATFORM_SUPER_ADMIN and actor_role != ROLE_PLATFORM_SUPER_ADMIN:
        return jsonify({'success': False, 'message': 'لا يمكن تعيين دور مدير المنصة إلا بواسطة platform_super_admin'}), 403
    if not user_id and not password:
        return jsonify({'success': False, 'message': 'كلمة المرور مطلوبة عند إنشاء مستخدم جديد'}), 400

    try:
        payload = {
            'id': user_id,
            'username': username,
            'role': role,
            'full_name': full_name,
            'is_active': is_active,
        }
        if password:
            payload['password_hash'] = hash_password(password)
        saved = pg_service.sync_user_to_pg(payload)
        actor = getattr(request, 'active_user', {}) or {}
        invalidate_user_auth_cache(saved.get('id') or user_id, username, tenant_id=actor.get('tenant_id'))
        log_audit_event('USERS', saved.get('id') or username, 'UPDATE' if user_id else 'INSERT', user_id=actor.get('id'), new_values={'username': username, 'role': role, 'is_active': is_active}, details=f"حفظ بيانات المستخدم {username}")
        return jsonify({'success': True, 'message': f'تم حفظ بيانات المستخدم {full_name} بنجاح 👑', 'user_id': saved.get('id'), 'user': saved}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@auth_bp.route('/api/users/delete', methods=['POST'])
@auth_bp.route('/api/users/<user_id>', methods=['DELETE'])
@require_roles(ROLE_ADMIN)
def delete_user(user_id=None):
    if user_id is None:
        data = request.get_json(silent=True) or {}
        user_id = str(data.get('id') or '').strip()
    if not user_id:
        return jsonify({'success': False, 'message': 'معرف المستخدم غير محدد'}), 400

    try:
        actor = getattr(request, 'active_user', {}) or {}
        code, body, deactivated = deactivate_user_tx(user_id, actor_id=actor.get('id'))
        if deactivated:
            invalidate_user_auth_cache(deactivated['id'], deactivated['username'], tenant_id=actor.get('tenant_id'))
        return jsonify(body), code
    except Exception as e:
        return _err(e)
