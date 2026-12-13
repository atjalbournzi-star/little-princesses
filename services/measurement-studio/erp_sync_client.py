# services/measurement-studio/erp_sync_client.py
# Secure Service-to-Service Client: measurement-studio -> erp-core measurements-sync
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
import uuid
import jwt
from cryptography.hazmat.primitives import serialization
from config import get_erp_core_url, get_jwt_issuer


def _load_service_private_key_pem() -> str:
    pem_env = (os.environ.get('SERVICE_JWT_PRIVATE_KEY_PEM') or os.environ.get('JWT_PRIVATE_KEY_PEM') or '').strip()
    if pem_env:
        return pem_env.replace('\\n', '\n')
    key_path = (os.environ.get('SERVICE_JWT_PRIVATE_KEY_PATH') or os.environ.get('JWT_PRIVATE_KEY_PATH') or '').strip()
    if not key_path:
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        key_path = os.path.join(repo_root, '.keys', 'erp_rs256_private.pem')
    if os.path.isfile(key_path):
        with open(key_path, 'r', encoding='utf-8') as f:
            return f.read()
    raise RuntimeError('Service JWT private key not configured (SERVICE_JWT_PRIVATE_KEY_PEM / PATH)')


def _mint_service_jwt(tenant_id: str) -> str:
    tid = str(tenant_id or '').strip()
    if not tid or tid.lower() == 'default':
        raise ValueError('Valid tenant_id is required to mint studio Service JWT')
    now = int(time.time())
    priv_pem = _load_service_private_key_pem()
    priv = serialization.load_pem_private_key(priv_pem.encode('utf-8'), password=None)
    pub_nums = priv.public_key().public_numbers()
    import base64
    n_b64 = base64.urlsafe_b64encode(pub_nums.n.to_bytes((pub_nums.n.bit_length() + 7) // 8, 'big')).rstrip(b'=').decode('ascii')
    e_b64 = base64.urlsafe_b64encode(pub_nums.e.to_bytes((pub_nums.e.bit_length() + 7) // 8, 'big')).rstrip(b'=').decode('ascii')
    kid = hashlib.sha256(f"{n_b64}.{e_b64}".encode('ascii')).hexdigest()[:16]
    claims = {
        'iss': get_jwt_issuer(),
        'aud': 'erp-core',
        'sub': 'svc:measurement-studio',
        'svc': 'measurement-studio',
        'tid': tid,
        'scopes': ['atelier:measurements:sync'],
        'token_type': 'service',
        'iat': now,
        'exp': now + 300,
        'jti': uuid.uuid4().hex,
    }
    return jwt.encode(claims, priv_pem, algorithm='RS256', headers={'kid': kid, 'typ': 'JWT'})


def sync_measurements_to_erp_core(
    order_id: str,
    session_id: str,
    measurements_data,
    idempotency_key: str = None,
    correlation_id: str = None,
    user_id: str = None,
    tenant_id: str = None,
) -> dict:
    """
    Calls erp-core POST /api/v1/internal/atelier/measurements-sync with RS256 Service JWT
    and Idempotency-Key. Never performs direct UPDATE on public.production_orders.
    """
    idem = (idempotency_key or '').strip() or f"studio-sync-{session_id or order_id}-{hashlib.sha256(json.dumps(measurements_data or [], sort_keys=True, default=str).encode('utf-8')).hexdigest()[:12]}"
    corr = (correlation_id or '').strip() or uuid.uuid4().hex
    token = _mint_service_jwt(tenant_id)
    endpoint = f"{get_erp_core_url()}/api/v1/internal/atelier/measurements-sync"
    body = json.dumps({
        'order_id': order_id,
        'session_id': session_id,
        'measurements_data': measurements_data or [],
    }, ensure_ascii=False).encode('utf-8')

    req = urllib.request.Request(
        endpoint,
        data=body,
        method='POST',
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {token}',
            'Idempotency-Key': idem,
            'X-Correlation-ID': corr,
            'X-User-Id': str(user_id or 'svc:measurement-studio'),
        },
    )
    try:
        if not req.full_url.lower().startswith(('http://', 'https://')): raise ValueError('Invalid ERP sync URL scheme')
        with urllib.request.urlopen(req, timeout=10) as resp:  # nosec B310
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return {'success': False, 'status_code': e.code, 'error': 'تعذر إتمام مزامنة المقاسات مع erp-core'}
    except TimeoutError:
        return {'success': False, 'status_code': 504, 'error': 'انتهت مهلة الاتصال بخدمة erp-core أثناء مزامنة المقاسات'}
    except Exception:
        return {'success': False, 'status_code': 503, 'error': 'تعذر الاتصال بخدمة erp-core لمزامنة المقاسات'}
