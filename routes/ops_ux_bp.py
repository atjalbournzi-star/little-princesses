# routes/ops_ux_bp.py
# Wave OPS_UX1: Print Templates Suite, Atelier SLA Watch & WhatsApp Business Notifications API
# Architectural Standards: Strictly <= 220 lines | ZERO SQL in routes | RBAC Enforced

from flask import Blueprint, g, jsonify, request
from services.pg.pg_print_templates import build_print_payload, get_atelier_sla_summary
from services.pg.pg_whatsapp_notifications import (
    enqueue_stage_notification,
    list_notification_logs,
    list_notification_templates,
    upsert_notification_template,
)
from services.security.rbac import ROLE_ADMIN, ROLE_WORKSHOP_MANAGER, ROLES_ALL, ROLES_SALES, ROLES_STAFF, require_roles

ops_ux_bp = Blueprint('ops_ux_bp', __name__)


def _resolve_tid() -> str:
    return str(getattr(g, 'tenant_id', '') or request.headers.get('X-Tenant-ID') or 'TENANT-01').strip()


@ops_ux_bp.route('/api/ops/print-payload/<template_type>/<path:entity_id>', methods=['GET'])
@require_roles(*ROLES_STAFF)
def get_ops_print_payload(template_type, entity_id):
    try:
        data = build_print_payload(template_type, entity_id, tenant_id=_resolve_tid())
        return jsonify({'success': True, 'data': data}), 200
    except LookupError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 404
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400


@ops_ux_bp.route('/api/ops/atelier/sla-summary', methods=['GET'])
@require_roles(*ROLES_ALL)
def ops_atelier_sla_summary():
    try:
        lim = int(request.args.get('limit') or 30)
    except (TypeError, ValueError):
        lim = 30
    data = get_atelier_sla_summary(tenant_id=_resolve_tid(), limit=lim)
    return jsonify({'success': True, 'data': data}), 200


@ops_ux_bp.route('/api/ops/notifications/templates', methods=['GET'])
@require_roles(*ROLES_STAFF)
def ops_list_notification_templates():
    data = list_notification_templates(_resolve_tid())
    return jsonify({'success': True, 'data': data, 'count': len(data)}), 200


@ops_ux_bp.route('/api/ops/notifications/templates', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_WORKSHOP_MANAGER)
def ops_save_notification_template():
    body = request.get_json(silent=True) or {}
    try:
        rec = upsert_notification_template(
            _resolve_tid(), body.get('stage_key'), body.get('template_name') or body.get('stage_key'),
            body.get('body_ar') or '', is_active=bool(body.get('is_active', True)),
            quiet_start_hour=int(body.get('quiet_start_hour', 22)),
            quiet_end_hour=int(body.get('quiet_end_hour', 8)),
            updated_by=str(getattr(g, 'user_id', '') or 'system'),
        )
        return jsonify({'success': True, 'data': rec}), 200
    except (ValueError, TypeError) as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400


@ops_ux_bp.route('/api/ops/notifications/dispatch', methods=['POST'])
@require_roles(*ROLES_SALES)
def ops_dispatch_notification():
    body = request.get_json(silent=True) or {}
    try:
        res = enqueue_stage_notification(
            _resolve_tid(), str(body.get('order_id') or ''), str(body.get('stage_key') or ''),
            phone=str(body.get('phone') or ''), customer_id=body.get('customer_id'),
            variables=body.get('variables') or {}, opt_out=bool(body.get('opt_out', False)),
            idempotency_key=body.get('idempotency_key'), async_dispatch=True,
        )
        return jsonify({'success': True, 'data': res}), 200
    except (ValueError, TypeError) as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400


@ops_ux_bp.route('/api/ops/notifications/logs', methods=['GET'])
@require_roles(*ROLES_STAFF)
def ops_list_notification_logs():
    order_id = request.args.get('order_id')
    try:
        lim = int(request.args.get('limit') or 50)
    except (TypeError, ValueError):
        lim = 50
    data = list_notification_logs(_resolve_tid(), order_id=order_id, limit=lim)
    return jsonify({'success': True, 'data': data, 'count': len(data)}), 200
