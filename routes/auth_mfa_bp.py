# routes/auth_mfa_bp.py
# Wave 38 (SEC6) REST API: MFA Enrollment/Confirm/Disable, Instant Logout/Logout-All & RS256 Key Rotation

from flask import Blueprint, jsonify, request
from routes.http_utils import api_error as _err
from services.security import (
    verify_auth_token, require_roles, idempotent_op, ROLES_ALL, ROLE_PLATFORM_SUPER_ADMIN,
)
from services.security.jwt_keys import rotate_signing_key
from services.security.rbac import invalidate_user_auth_cache
from services.pg.pg_session_security import revoke_single_token, revoke_all_user_sessions
from services.pg.pg_mfa_service import enroll_mfa_for_user, confirm_mfa_for_user, disable_mfa_for_user

auth_mfa_bp = Blueprint("auth_mfa_bp", __name__)


def _bearer_claims():
    hdr = (request.headers.get("Authorization") or "").strip()
    raw = hdr.split(" ", 1)[1].strip() if hdr.startswith("Bearer ") else ""
    return verify_auth_token(raw) if raw else None


@auth_mfa_bp.route("/api/auth/logout", methods=["POST"])
@require_roles(*ROLES_ALL)
def logout_single_session():
    user = getattr(request, "active_user", {}) or {}
    claims = _bearer_claims() or {}
    jti = claims.get("jti")
    if not jti:
        return jsonify({"success": False, "message": "التوكن الحالي لا يحتوي على معرف جلسة jti"}), 400
    try:
        res = revoke_single_token(
            jti=jti, user_id=user.get("id"), tenant_id=user.get("tenant_id"),
            expires_at_ts=claims.get("exp"), reason="LOGOUT", actor_id=user.get("id"),
        )
        return jsonify({"success": True, "data": res}), 200
    except Exception as exc:
        return _err(exc)


@auth_mfa_bp.route("/api/auth/logout-all", methods=["POST"])
@require_roles(*ROLES_ALL)
def logout_all_sessions():
    user = getattr(request, "active_user", {}) or {}
    try:
        res = revoke_all_user_sessions(
            user_id=user.get("id"), tenant_id=user.get("tenant_id"),
            reason="LOGOUT_ALL", actor_id=user.get("id"),
        )
        invalidate_user_auth_cache(user.get("id"), user.get("username"), tenant_id=user.get("tenant_id"))
        return jsonify({"success": True, "data": res}), 200
    except Exception as exc:
        return _err(exc)


@auth_mfa_bp.route("/api/auth/mfa/enroll", methods=["POST"])
@require_roles(*ROLES_ALL)
@idempotent_op("auth_mfa_enroll")
def mfa_enroll_route():
    user = getattr(request, "active_user", {}) or {}
    try:
        data = enroll_mfa_for_user(user.get("id"), user.get("tenant_id"))
        return jsonify({"success": True, "data": data}), 200
    except Exception as exc:
        return _err(exc)


@auth_mfa_bp.route("/api/auth/mfa/confirm", methods=["POST"])
@require_roles(*ROLES_ALL)
def mfa_confirm_route():
    user = getattr(request, "active_user", {}) or {}
    body = request.get_json(silent=True) or {}
    code = str(body.get("code") or body.get("totp_code") or "").strip()
    if not code:
        return jsonify({"success": False, "message": "يرجى إدخال رمز المصادقة الثنائية"}), 400
    try:
        data = confirm_mfa_for_user(user.get("id"), user.get("tenant_id"), code)
        invalidate_user_auth_cache(user.get("id"), user.get("username"), tenant_id=user.get("tenant_id"))
        return jsonify({"success": True, "data": data}), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 401
    except Exception as exc:
        return _err(exc)


@auth_mfa_bp.route("/api/auth/mfa/disable", methods=["POST"])
@require_roles(*ROLES_ALL)
def mfa_disable_route():
    user = getattr(request, "active_user", {}) or {}
    body = request.get_json(silent=True) or {}
    totp_code = str(body.get("code") or body.get("totp_code") or "").strip() or None
    backup_code = str(body.get("backup_code") or "").strip() or None
    try:
        data = disable_mfa_for_user(
            user.get("id"), user.get("tenant_id"),
            totp_code=totp_code, backup_code=backup_code, actor_id=user.get("id"),
        )
        invalidate_user_auth_cache(user.get("id"), user.get("username"), tenant_id=user.get("tenant_id"))
        return jsonify({"success": True, "data": data}), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 401
    except Exception as exc:
        return _err(exc)


@auth_mfa_bp.route("/api/auth/keys/rotate", methods=["POST"])
@require_roles(ROLE_PLATFORM_SUPER_ADMIN)
@idempotent_op("auth_keys_rotate")
def rotate_jwt_keys_route():
    try:
        res = rotate_signing_key()
        return jsonify({"success": True, "data": res}), 200
    except Exception as exc:
        return _err(exc)
