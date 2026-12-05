# services/measurement-studio/error_utils.py
# Safe Error Sanitizer for Measurement Studio Satellite (Prevents str(e) Leakage)
# Architectural Standards: Strictly <= 220 lines per file

import logging
import re
from flask import jsonify

_LOGGER = logging.getLogger('measurement_studio.errors')
_SENSITIVE_PAT = re.compile(
    r'traceback|psycopg2|postgres|select\s|insert\s|update\s|delete\s|relation\s|column\s|'
    r'syntax error|file\s+"|c:\\|/services/|password|secret|dsn|key=|token',
    re.IGNORECASE,
)
_GENERIC_400 = 'بيانات الطلب غير صالحة في استوديو المقاسات'
_GENERIC_500 = 'حدث خطأ داخلي في خدمة استوديو المقاسات'


def studio_error_response(exc: Exception, *, status_code: int = 500, extra: dict = None, allow_client_msg: bool = False):
    raw = str(exc or '').strip()
    _LOGGER.warning('Studio route error [%s]: %s', type(exc).__name__, raw[:300])
    is_client = allow_client_msg or isinstance(exc, (ValueError, KeyError, LookupError))
    code = status_code if allow_client_msg else (400 if is_client else 500)
    if is_client and raw and not _SENSITIVE_PAT.search(raw):
        msg = raw[:200]
    else:
        msg = _GENERIC_400 if code < 500 else _GENERIC_500
    payload = {'success': False, 'error': msg, 'message': msg}
    if extra:
        payload.update(extra)
    return jsonify(payload), code
