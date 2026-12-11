# routes/internal_bp.py
# Internal Service-to-Service Endpoints (Service JWT + Mandatory Idempotency-Key)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify, g
from services.security import verify_service_token, idempotent_op
from services.pg.pg_production_measurements import sync_production_measurements_pg
from routes.http_utils import api_error as _err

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

    g.tenant_id = str(svc_claims.get('tid') or '').strip()
    raw_json = request.get_json(silent=True)
    if raw_json is None or not isinstance(raw_json, dict):
        return jsonify({'success': False, 'error': 'Payload must be a JSON object'}), 400
    data = raw_json
    order_id = str(data.get('order_id') or '').strip()
    session_id = str(data.get('session_id') or '').strip()
    measurements_data = data.get('measurements_data')
    if measurements_data is None:
        measurements_data = data.get('measurements_spec') or []
    if not isinstance(measurements_data, (list, dict)):
        return jsonify({'success': False, 'error': 'measurements_data must be a JSON array or object'}), 400

    if not order_id and not session_id:
        return jsonify({'success': False, 'error': 'order_id is required'}), 400

    actor_id = (request.headers.get('X-User-Id') or svc_claims.get('sub') or 'svc:measurement-studio').strip()
    correlation_id = getattr(g, 'correlation_id', '') or (request.headers.get('X-Correlation-ID') or '').strip()

    try:
        updated_rows = sync_production_measurements_pg(
            order_id, session_id, measurements_data,
            actor_id=actor_id, correlation_id=correlation_id,
            idem_key=idem_key, source_service=svc_claims.get('svc'),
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
        return _err(e)
