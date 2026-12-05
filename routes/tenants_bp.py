# routes/tenants_bp.py
# Multi-Tenant Profile & Platform Super-Admin Provisioning Blueprint (Zero SQL)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify, g
from services.security import (
    require_roles,
    ROLE_PLATFORM_SUPER_ADMIN,
    ROLES_ALL,
    idempotent_op,
    translate_shield_error,
)
from services.security.rbac import invalidate_user_auth_cache
from services.pg.pg_tenant_provisioning import (
    list_all_tenants,
    get_tenant_profile,
    provision_tenant_atomic,
    set_tenant_status,
)

tenants_bp = Blueprint('tenants_bp', __name__)


@tenants_bp.route('/api/v1/tenants/current', methods=['GET'])
@tenants_bp.route('/api/tenants/current', methods=['GET'])
@require_roles(*ROLES_ALL)
def get_current_tenant_route():
    try:
        tid = getattr(g, 'tenant_id', None)
        tenant = get_tenant_profile(tid)
        if not tenant:
            return jsonify({'success': False, 'error': 'Tenant not found'}), 404
        return jsonify({'success': True, 'tenant': tenant, 'data': tenant}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@tenants_bp.route('/api/v1/platform/tenants', methods=['GET'])
@tenants_bp.route('/api/tenants', methods=['GET'])
@require_roles(ROLE_PLATFORM_SUPER_ADMIN)
def list_tenants_route():
    try:
        tenants = list_all_tenants()
        return jsonify({'success': True, 'tenants': tenants, 'data': tenants, 'count': len(tenants)}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@tenants_bp.route('/api/v1/platform/tenants', methods=['POST'])
@tenants_bp.route('/api/tenants', methods=['POST'])
@require_roles(ROLE_PLATFORM_SUPER_ADMIN)
@idempotent_op('tenant_provision')
def provision_tenant_route():
    try:
        actor = getattr(request, 'active_user', {}) or {}
        res = provision_tenant_atomic(request.get_json(silent=True) or {}, actor_id=actor.get('id'))
        return jsonify({'success': True, **res}), 201
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@tenants_bp.route('/api/v1/platform/tenants/<tenant_id>/status', methods=['PATCH'])
@require_roles(ROLE_PLATFORM_SUPER_ADMIN)
def update_tenant_status_route(tenant_id):
    try:
        data = request.get_json(silent=True) or {}
        if 'is_active' not in data:
            return jsonify({'success': False, 'error': 'is_active boolean is required'}), 400
        actor = getattr(request, 'active_user', {}) or {}
        updated = set_tenant_status(tenant_id, bool(data.get('is_active')), actor_id=actor.get('id'))
        if not updated:
            return jsonify({'success': False, 'error': 'Tenant not found'}), 404
        invalidate_user_auth_cache(tenant_id=tenant_id)
        return jsonify({'success': True, 'tenant': updated, 'data': updated}), 200
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
