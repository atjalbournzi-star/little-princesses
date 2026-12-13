# routes/sync_bp.py
# Local-First Offline Outbox & Cloud Sync API Blueprint (Zero SQL)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, g, jsonify, request
from services.security import ROLE_ACCOUNTANT, ROLE_ADMIN, ROLES_ALL, require_roles, translate_shield_error
from services.sync import (
    get_sync_status,
    ingest_sync_batch,
    list_outbox_events,
    retry_failed_events,
    run_sync_cycle,
)

sync_bp = Blueprint('sync_bp', __name__)


@sync_bp.route('/api/v1/sync/status', methods=['GET'])
@require_roles(*ROLES_ALL)
def get_sync_status_route():
    try:
        data = get_sync_status(tenant_id=getattr(g, 'tenant_id', None))
        return jsonify({'success': True, 'data': data, **data}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/outbox', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_sync_outbox_route():
    try:
        status = request.args.get('status')
        limit = request.args.get('limit', 50, type=int)
        rows = list_outbox_events(status=status, limit=limit, tenant_id=getattr(g, 'tenant_id', None))
        return jsonify({'success': True, 'data': rows, 'events': rows, 'count': len(rows)}), 200
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/trigger', methods=['POST'])
@require_roles(ROLE_ADMIN)
def trigger_sync_route():
    try:
        body = request.get_json(silent=True) or {}
        batch_size = int(body.get('batch_size', 25))
        res = run_sync_cycle(tenant_id=getattr(g, 'tenant_id', None), batch_size=batch_size)
        return jsonify({'success': True, 'data': res, **res}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/retry-failed', methods=['POST'])
@require_roles(ROLE_ADMIN)
def retry_failed_sync_route():
    try:
        requeued = retry_failed_events(tenant_id=getattr(g, 'tenant_id', None))
        return jsonify({'success': True, 'requeued': requeued}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/ingest', methods=['POST'])
@require_roles(ROLE_ADMIN)
def ingest_sync_batch_route():
    try:
        body = request.get_json(silent=True) or {}
        events = body.get('events')
        if not isinstance(events, list):
            return jsonify({'success': False, 'error': 'events list is required'}), 400
        res = ingest_sync_batch(events, tenant_id=getattr(g, 'tenant_id', None))
        status_code = 400 if res.get('rejected', 0) > 0 and res.get('applied', 0) == 0 else 200
        return jsonify({'success': status_code == 200, 'data': res, **res}), status_code
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
