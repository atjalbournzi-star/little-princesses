# routes/sync_bp.py
# Local-First Outbox & Cloud-to-Local Safe Inbox API Blueprint (Zero SQL)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, g, jsonify, request
from services.security import ROLE_ACCOUNTANT, ROLE_ADMIN, ROLES_ALL, require_roles, translate_shield_error
from services.sync import (
    InboxConflictError,
    approve_cloud_inbox_item,
    enqueue_cloud_inbox_item,
    get_full_sync_status,
    ingest_sync_batch,
    list_cloud_inbox,
    list_outbox_events,
    pull_cloud_inbox,
    reject_cloud_inbox_item,
    retry_failed_events,
    run_sync_cycle,
)

sync_bp = Blueprint('sync_bp', __name__)


def _actor_username() -> str:
    user = getattr(g, 'current_user', None) or getattr(g, 'user', None) or {}
    if isinstance(user, dict):
        return str(user.get('username') or user.get('id') or 'admin')[:64]
    return 'admin'


@sync_bp.route('/api/v1/sync/status', methods=['GET'])
@require_roles(*ROLES_ALL)
def get_sync_status_route():
    try:
        data = get_full_sync_status(tenant_id=getattr(g, 'tenant_id', None))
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


@sync_bp.route('/api/v1/sync/inbox', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_cloud_inbox_route():
    try:
        status = request.args.get('status')
        record_type = request.args.get('record_type')
        limit = request.args.get('limit', 50, type=int)
        rows = list_cloud_inbox(
            status=status, record_type=record_type, limit=limit, tenant_id=getattr(g, 'tenant_id', None)
        )
        return jsonify({'success': True, 'data': rows, 'items': rows, 'count': len(rows)}), 200
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/inbox', methods=['POST'])
@require_roles(ROLE_ADMIN)
def enqueue_cloud_inbox_route():
    try:
        body = request.get_json(silent=True) or {}
        res = enqueue_cloud_inbox_item(
            record_type=body.get('record_type'),
            payload=body.get('payload') if isinstance(body.get('payload'), dict) else (body.get('payload_json') or {}),
            cloud_ref_id=body.get('cloud_ref_id'),
            idempotency_key=body.get('idempotency_key'),
            source_node_id=body.get('source_node_id') or 'CLOUD-EDGE-01',
            tenant_id=getattr(g, 'tenant_id', None),
        )
        code = 201 if res.get('inserted') else 200
        return jsonify({'success': True, 'data': res, **res}), code
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/pull', methods=['POST'])
@require_roles(ROLE_ADMIN)
def pull_cloud_inbox_route():
    try:
        body = request.get_json(silent=True) or {}
        batch_size = int(body.get('batch_size', 25))
        res = pull_cloud_inbox(tenant_id=getattr(g, 'tenant_id', None), batch_size=batch_size)
        return jsonify({'success': True, 'data': res, **res}), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/inbox/<int:inbox_id>/approve', methods=['POST'])
@require_roles(ROLE_ADMIN)
def approve_cloud_inbox_route(inbox_id):
    try:
        body = request.get_json(silent=True) or {}
        res = approve_cloud_inbox_item(
            inbox_id=inbox_id,
            reviewed_by=_actor_username(),
            local_entity_id=body.get('local_entity_id'),
            review_note=body.get('review_note'),
            tenant_id=getattr(g, 'tenant_id', None),
        )
        return jsonify({'success': True, 'data': res, **res}), 200
    except LookupError as le:
        return jsonify({'success': False, 'error': str(le), 'message': str(le)}), 404
    except InboxConflictError as ce:
        return jsonify({'success': False, 'error': str(ce), 'message': str(ce)}), 409
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@sync_bp.route('/api/v1/sync/inbox/<int:inbox_id>/reject', methods=['POST'])
@require_roles(ROLE_ADMIN)
def reject_cloud_inbox_route(inbox_id):
    try:
        body = request.get_json(silent=True) or {}
        res = reject_cloud_inbox_item(
            inbox_id=inbox_id,
            reviewed_by=_actor_username(),
            review_note=body.get('review_note'),
            tenant_id=getattr(g, 'tenant_id', None),
        )
        return jsonify({'success': True, 'data': res, **res}), 200
    except LookupError as le:
        return jsonify({'success': False, 'error': str(le), 'message': str(le)}), 404
    except InboxConflictError as ce:
        return jsonify({'success': False, 'error': str(ce), 'message': str(ce)}), 409
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve), 'message': str(ve)}), 400
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code