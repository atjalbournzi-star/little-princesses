# services/measurement-studio/routes.py
# Flask Blueprint for Measurement Studio Satellite Microservice
# Architectural Standards: Strictly <= 220 lines per file

import base64
import os
from flask import Blueprint, request, jsonify, g, send_from_directory
from security import require_studio_roles, STUDIO_ALLOWED_ROLES, STUDIO_APPROVE_ROLES, STUDIO_WRITE_ROLES
from repository import (
    SessionLockedError, save_studio_session, get_session_by_order, get_recent_sessions, mark_session_approved,
)
from storage import get_studio_media_dir, resolve_safe_studio_path
from erp_sync_client import sync_measurements_to_erp_core
from subpixel_a4_detector import detect_a4_corners_subpixel
from error_utils import studio_error_response

studio_bp = Blueprint('studio_bp', __name__)


def _json_object_or_400():
    raw = request.get_json(silent=True)
    if raw is None or not isinstance(raw, dict):
        return None, (jsonify({'success': False, 'error': 'حمولة الطلب يجب أن تكون كائن JSON صالح'}), 400)
    return raw, None


@studio_bp.route('/api/v1/studio/health', methods=['GET'])
@studio_bp.route('/health', methods=['GET'])
def studio_health():
    return jsonify({
        'status': 'ok',
        'service': 'measurement-studio',
        'version': '2.0.0',
        'schema': 'studio',
        'auth': 'RS256-JWKS',
    }), 200


@studio_bp.route('/api/v1/studio/media/<path:storage_key>', methods=['GET'])
@require_studio_roles(*STUDIO_ALLOWED_ROLES)
def serve_studio_media(storage_key):
    try:
        tid = getattr(g, 'tenant_id', None)
        full_path = resolve_safe_studio_path(storage_key, expected_tenant_id=tid)
        if not os.path.isfile(full_path):
            return jsonify({'success': False, 'error': 'Media not found'}), 404
        return send_from_directory(os.path.dirname(full_path), os.path.basename(full_path))
    except PermissionError:
        return jsonify({'success': False, 'error': 'Cross-tenant studio media access denied'}), 403
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid media storage key'}), 400


@studio_bp.route('/api/v1/studio/save', methods=['POST'])
@studio_bp.route('/api/measurements/studio/save', methods=['POST'])
@require_studio_roles(*STUDIO_WRITE_ROLES)
def save_session():
    try:
        payload, err = _json_object_or_400()
        if err:
            return err
        actor = (getattr(g, 'user', None) or {}).get('username') or ''
        res = save_studio_session(payload, actor_name=actor)
        return jsonify({
            'success': True,
            'data': res,
            'message': 'تم حفظ وتحديث جلسة المعايرة والمقاسات بنجاح 📐',
        }), 200
    except SessionLockedError as e:
        return studio_error_response(e, status_code=409, allow_client_msg=True, extra={'locked': True})
    except Exception as e:
        return studio_error_response(e)


@studio_bp.route('/api/v1/studio/recent', methods=['GET'])
@studio_bp.route('/api/measurements/studio/recent', methods=['GET'])
@require_studio_roles(*STUDIO_ALLOWED_ROLES)
def list_recent():
    try:
        limit = max(1, min(int(request.args.get('limit', 20)), 100))
        res = get_recent_sessions(limit)
        return jsonify({'success': True, 'data': res, 'count': len(res)}), 200
    except Exception as e:
        return studio_error_response(e, extra={'data': []})


@studio_bp.route('/api/v1/studio/<order_id>', methods=['GET'])
@studio_bp.route('/api/measurements/studio/<order_id>', methods=['GET'])
@require_studio_roles(*STUDIO_ALLOWED_ROLES)
def get_by_path(order_id):
    try:
        res = get_session_by_order(order_id)
        if res:
            return jsonify({'success': True, 'data': res}), 200
        return jsonify({'success': False, 'error': f'لم يتم العثور على جلسة للطلب: {order_id}', 'data': None}), 404
    except Exception as e:
        return studio_error_response(e, extra={'data': None})


@studio_bp.route('/api/v1/studio', methods=['GET'])
@studio_bp.route('/api/measurements/studio', methods=['GET'])
@require_studio_roles(*STUDIO_ALLOWED_ROLES)
def get_by_query():
    order_param = request.args.get('order') or request.args.get('order_id') or request.args.get('id')
    if not order_param:
        return jsonify({'success': False, 'error': 'معرف الطلب مطلوب'}), 400
    res = get_session_by_order(order_param)
    if res:
        return jsonify({'success': True, 'data': res}), 200
    return jsonify({'success': False, 'error': 'لم يتم العثور على جلسة', 'data': None}), 404


@studio_bp.route('/api/v1/studio/approve', methods=['POST'])
@studio_bp.route('/api/measurements/studio/approve', methods=['POST'])
@require_studio_roles(*STUDIO_APPROVE_ROLES)
def approve_session():
    try:
        payload, err = _json_object_or_400()
        if err:
            return err
        data = payload.get('data') if isinstance(payload.get('data'), dict) else payload
        target = str(data.get('id') or data.get('order_id') or data.get('orderId') or '').strip()
        next_status = str(data.get('status') or 'approved').strip()
        row = mark_session_approved(target, next_status)

        sync_result = sync_measurements_to_erp_core(
            order_id=str(row.get('order_id') or target),
            session_id=str(row.get('id') or ''),
            measurements_data=row.get('measurements_data') or [],
            idempotency_key=getattr(g, 'idempotency_key', ''),
            correlation_id=getattr(g, 'correlation_id', ''),
            user_id=(getattr(g, 'user', None) or {}).get('id'),
            tenant_id=getattr(g, 'tenant_id', None),
        )
        sync_ok = isinstance(sync_result, dict) and sync_result.get('success') is True
        if not sync_ok:
            return jsonify({
                'success': False,
                'sync_pending': True,
                'data': row,
                'erp_sync': sync_result,
                'error': 'تم اعتماد الجلسة في الاستوديو لكن فشلت المزامنة مع erp-core (sync_pending)',
                'message': 'تعذرت مزامنة المقاسات المعتمدة مع erp-core  يرجى إعادة المحاولة',
            }), 502
        return jsonify({
            'success': True,
            'sync_pending': False,
            'data': row,
            'erp_sync': sync_result,
            'message': 'تم اعتماد المقاسات ومزامنتها مع erp-core بنجاح',
        }), 200
    except Exception as e:
        return studio_error_response(e)


@studio_bp.route('/api/v1/studio/detect-a4-subpixel', methods=['POST'])
@studio_bp.route('/api/measurements/studio/detect-a4-subpixel', methods=['POST'])
@require_studio_roles(*STUDIO_WRITE_ROLES)
def detect_a4():
    try:
        payload, err = _json_object_or_400()
        if err:
            return err
        img_b64 = payload.get('image') or payload.get('image_base64') or ''
        if ',' in img_b64:
            img_b64 = img_b64.split(',', 1)[1]
        raw_bytes = base64.b64decode(img_b64)
        result = detect_a4_corners_subpixel(raw_bytes)
        return jsonify(result), (200 if result.get('success') else 422)
    except Exception as e:
        return studio_error_response(e)
