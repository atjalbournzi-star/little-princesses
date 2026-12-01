# routes/internal_bp.py
# Internal Service-to-Service Endpoints (Service JWT + Mandatory Idempotency-Key)
# Architectural Standards: Strictly <= 220 lines per file

import json
from flask import Blueprint, request, jsonify, g
from db_client import get_db_cursor
from services.security import verify_service_token, idempotent_op, translate_shield_error
from services.pg.pg_audit import log_audit_event

internal_bp = Blueprint('internal_bp', __name__)


def _extract_bearer_token() -> str:
    auth = (request.headers.get('Authorization') or '').strip()
    if not auth.startswith('Bearer '):
        return ''
    return auth.split(' ', 1)[1].strip()


@internal_bp.route('/api/v1/internal/atelier/measurements-sync', methods=['POST'])
@idempotent_op('internal.atelier.measurements_sync')
def sync_atelier_measurements():
    """
    Atomic internal endpoint called exclusively by measurement-studio using a
    signed RS256 Service JWT (scope: atelier:measurements:sync) + Idempotency-Key.
    Updates public.production_orders.measurements_spec and records audit_logs.
    """
    idem_key = (request.headers.get('Idempotency-Key') or request.headers.get('idempotency-key') or '').strip()
    if not idem_key:
        return jsonify({
            'success': False,
            'error': 'Idempotency-Key header is mandatory for measurements-sync',
            'message': 'مفتاح منع التكرار (Idempotency-Key) إلزامي لمزامنة المقاسات',
        }), 400

    svc_claims = verify_service_token(_extract_bearer_token(), required_scope='atelier:measurements:sync')
    if not svc_claims:
        return jsonify({
            'success': False,
            'error': 'Valid Service JWT with scope atelier:measurements:sync is required',
            'message': 'يتطلب توكن خدمة (Service JWT) صالح بصلاحية atelier:measurements:sync',
        }), 403

    data = request.get_json(silent=True) or {}
    order_id = str(data.get('order_id') or '').strip()
    session_id = str(data.get('session_id') or '').strip()
    measurements_data = data.get('measurements_data')
    if measurements_data is None:
        measurements_data = data.get('measurements_spec') or []

    if not order_id and not session_id:
        return jsonify({'success': False, 'error': 'order_id is required'}), 400

    actor_id = (request.headers.get('X-User-Id') or svc_claims.get('sub') or 'svc:measurement-studio').strip()
    correlation_id = getattr(g, 'correlation_id', '') or (request.headers.get('X-Correlation-ID') or '').strip()
    spec_json = json.dumps(measurements_data, ensure_ascii=False)

    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("""
                UPDATE public.production_orders
                SET measurements_spec = %s::jsonb, updated_at = CURRENT_TIMESTAMP
                WHERE order_id = %s OR production_order_no = %s OR id::text = %s
                RETURNING id, order_id, production_order_no, measurements_spec, updated_at;
            """, (spec_json, order_id, f"PO-{order_id}", order_id))
            updated_rows = [dict(r) for r in (cur.fetchall() or [])]

            log_audit_event(
                'PRODUCTION_ORDER_MEASUREMENTS',
                order_id or session_id,
                'MEASUREMENTS_SYNC',
                user_id=actor_id,
                new_values={
                    'session_id': session_id,
                    'updated_count': len(updated_rows),
                    'correlation_id': correlation_id,
                    'idempotency_key': idem_key,
                    'source_service': svc_claims.get('svc'),
                },
                details=f"مزامنة مقاسات معتمدة من measurement-studio للطلب {order_id}",
                cur=cur,
            )

        return jsonify({
            'success': True,
            'synced': True,
            'order_id': order_id,
            'session_id': session_id,
            'updated_count': len(updated_rows),
            'production_orders': updated_rows,
            'correlation_id': correlation_id,
        }), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
