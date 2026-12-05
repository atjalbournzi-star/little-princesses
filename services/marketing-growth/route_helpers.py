# services/marketing-growth/route_helpers.py
# Shared Flask JSON Route Helpers & Safe Error Translator for marketing-growth Microservice
# Architectural Standards: Strictly <= 220 lines per file

import logging
import re
from flask import jsonify, request

_MKT_LOG = logging.getLogger('marketing_growth.routes')
_LEAK_GUARD = re.compile(
    r'traceback|psycopg2|postgres|select\s|insert\s|update\s|delete\s|relation\s|'
    r'column\s|syntax error|file\s+"|c:\\|/services/|password|secret|dsn|token',
    re.IGNORECASE,
)
_MSG_BAD_REQ = 'بيانات الطلب غير صالحة'
_MSG_NOT_FOUND = 'العنصر المطلوب غير موجود'
_MSG_INTERNAL = 'حدث خطأ داخلي في خدمة التسويق والنمو'


def safe_error_response(exc: Exception, *, default_code: int = 500, extra: dict = None):
    """Logs internal details server-side and returns a sanitized Arabic error JSON to clients."""
    if exc.__class__.__name__ == "RequestEntityTooLarge" or getattr(exc, "code", None) == 413:
        msg_413 = "\u062d\u062c\u0645 \u0627\u0644\u0637\u0644\u0628 \u064a\u062a\u062c\u0627\u0648\u0632 \u0627\u0644\u062d\u062f \u0627\u0644\u0645\u0633\u0645\u0648\u062d (5MB)"
        return jsonify({"success": False, "error": msg_413, "message": msg_413}), 413
    detail = str(exc or '').strip()
    _MKT_LOG.warning('Marketing route error [%s]: %s', type(exc).__name__, detail[:300])
    low = detail.lower()
    is_not_found = isinstance(exc, LookupError) or ('not found' in low) or ('غير موجود' in detail)
    if is_not_found and isinstance(exc, (ValueError, LookupError)):
        code, safe_msg = 404, (detail[:180] if not _LEAK_GUARD.search(detail) else _MSG_NOT_FOUND)
    elif isinstance(exc, ValueError):
        code = 400
        safe_msg = detail[:180] if (detail and not _LEAK_GUARD.search(detail)) else _MSG_BAD_REQ
    else:
        code = default_code if default_code >= 500 else 500
        safe_msg = _MSG_INTERNAL
    body = {'success': False, 'error': safe_msg, 'message': safe_msg}
    if extra:
        body.update(extra)
    return jsonify(body), code


def json_list_call(fetcher, key='data'):
    try:
        return jsonify({'success': True, key: fetcher()}), 200
    except Exception as e:
        return safe_error_response(e, extra={key: []})


def json_write_call(handler, message):
    try:
        data = request.get_json(silent=True) or {}
        row = handler(data)
        return jsonify({'success': True, 'data': row, 'message': message}), 200
    except Exception as e:
        return safe_error_response(e)


def json_data_call(fetcher):
    try:
        return jsonify({'success': True, 'data': fetcher()}), 200
    except Exception as e:
        return safe_error_response(e)


def json_update_call(handler, item_id, message):
    try:
        data = request.get_json(silent=True) or {}
        row = handler(item_id, data)
        return jsonify({'success': True, 'data': row, 'message': message}), 200
    except Exception as e:
        return safe_error_response(e)
