# services/marketing-growth/routes_internal.py
# Internal Service-to-Service Blueprint for Attribution Sync (Service JWT + Idempotency-Key)
# Architectural Standards: Strictly <= 220 lines per file

from route_helpers import safe_error_response
from flask import Blueprint, request, jsonify
from security import require_service_token
from repository_attribution import sync_attribution_event

marketing_internal_bp = Blueprint('marketing_internal_bp', __name__)


@marketing_internal_bp.route('/api/v1/internal/marketing/attribution-sync', methods=['POST'])
@require_service_token('marketing:attribution:sync')
def attribution_sync():
    idem_key = (
        request.headers.get('Idempotency-Key')
        or request.headers.get('idempotency-key')
        or ''
    ).strip()
    if not idem_key:
        return jsonify({
            'success': False,
            'error': 'Idempotency-Key header is mandatory for attribution-sync',
        }), 400

    raw_json = request.get_json(silent=True)
    if raw_json is None or not isinstance(raw_json, dict):
        return jsonify({'success': False, 'error': 'Payload must be a JSON object'}), 400
    payload = raw_json
    try:
        res = sync_attribution_event(payload, idem_key)
        if res.get('conflict'):
            return jsonify({'success': False, 'error': res.get('error')}), 409
        return jsonify(res.get('body') or {'success': True}), int(res.get('status_code') or 200)
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as exc:
        return safe_error_response(exc)
