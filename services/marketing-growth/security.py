# services/marketing-growth/security.py
# Local RS256 JWKS Verification, RBAC Guard & Strict HMAC-SHA256 Webhook Verifier
# Architectural Standards: Strictly <= 220 lines per file

from functools import wraps
import hashlib
import hmac
import json
import os
from pathlib import Path
import threading
import time
import urllib.request
import uuid
import jwt
from jwt.algorithms import RSAAlgorithm
from flask import request, jsonify, g
from config import get_jwks_url, get_jwt_issuer, get_jwt_audience, get_service_audience, get_webhook_hmac_secret

_JWKS_LOCK = threading.RLock()
_JWKS_CACHE = {'keys': {}, 'fetched_at': 0.0}
_JWKS_TTL_SECONDS = 300.0

_CONTRACTS_FILE = Path(os.environ.get('ERP_CONTRACTS_PATH') or (Path(__file__).resolve().parents[2] / 'shared' / 'contracts' / 'erp_contracts.json'))
_CONTRACTS_DOC = json.loads(_CONTRACTS_FILE.read_text(encoding='utf-8'))
_CONTRACT_ROLES = _CONTRACTS_DOC['roles']
ROLE_PLATFORM_SUPER_ADMIN = _CONTRACT_ROLES['PLATFORM_SUPER_ADMIN']
ROLE_ADMIN = _CONTRACT_ROLES['ADMIN']
ROLE_ACCOUNTANT = _CONTRACT_ROLES['ACCOUNTANT']
ROLE_WORKSHOP_MANAGER = _CONTRACT_ROLES['WORKSHOP_MANAGER']
ROLE_DATA_ENTRY = _CONTRACT_ROLES['DATA_ENTRY']
ROLE_SALES_REP = _CONTRACT_ROLES['SALES_REP']
ROLE_TAILOR = _CONTRACT_ROLES['TAILOR']

ROLE_ALIASES = dict(_CONTRACTS_DOC.get('role_aliases') or {})
_VALID_ROLES = frozenset(_CONTRACT_ROLES.values())

MARKETING_READ_ROLES = tuple((_CONTRACTS_DOC.get('module_permissions') or {}).get('marketing') or (ROLE_ADMIN,))
MARKETING_WRITE_ROLES = MARKETING_READ_ROLES
MARKETING_WEIGHT_EDIT_ROLES = (ROLE_ADMIN,)


def normalize_role(role_str: str) -> str:
    raw = str(role_str or '').strip()
    if not raw:
        return ''
    low = raw.lower()
    return low if low in _VALID_ROLES else (ROLE_ALIASES.get(raw) or ROLE_ALIASES.get(low) or '')


def _parse_jwks_keys(jwks_doc: dict) -> dict:
    keys = {}
    for item in (jwks_doc or {}).get('keys', []):
        kid = item.get('kid')
        if kid and item.get('kty') == 'RSA':
            keys[kid] = RSAAlgorithm.from_jwk(json.dumps(item))
    return keys


def _fetch_jwks(force: bool = False) -> dict:
    now = time.monotonic()
    with _JWKS_LOCK:
        cached = dict(_JWKS_CACHE['keys']) if _JWKS_CACHE['keys'] else {}
        if not force and cached and (now - _JWKS_CACHE['fetched_at'] < _JWKS_TTL_SECONDS):
            return cached

    static_pem = (os.environ.get('JWKS_PUBLIC_KEY_PEM') or '').strip()
    if static_pem:
        return {'_static': static_pem.replace('\\n', '\n')}

    try:
        req = urllib.request.Request(get_jwks_url(), headers={'Accept': 'application/json'})
        if not req.full_url.lower().startswith(('http://', 'https://')): raise ValueError('Invalid JWKS URL scheme')
        with urllib.request.urlopen(req, timeout=5) as resp:  # nosec B310
            doc = json.loads(resp.read().decode('utf-8'))
        parsed = _parse_jwks_keys(doc)
        if parsed:
            with _JWKS_LOCK:
                _JWKS_CACHE['keys'] = parsed
                _JWKS_CACHE['fetched_at'] = time.monotonic()
            return parsed
    except Exception:
        if cached:
            return cached
        raise
    return cached


def _decode_rs256_token(token: str, expected_audience: str, jwks_override: dict = None):
    if not token or token.count('.') != 2:
        return None
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get('kid')
        if jwks_override is not None:
            keys = _parse_jwks_keys(jwks_override)
        else:
            keys = _fetch_jwks(force=False)
            if kid and kid not in keys and '_static' not in keys:
                keys = _fetch_jwks(force=True)
        pub_key = keys.get(kid) or keys.get('_static') or (next(iter(keys.values())) if keys else None)
        if not pub_key:
            return None
        return jwt.decode(
            token,
            pub_key,
            algorithms=['RS256'],
            issuer=get_jwt_issuer(),
            audience=expected_audience,
            options={'require': ['exp', 'iat', 'sub']},
        )
    except Exception:
        return None


def verify_user_jwt(token: str, jwks_override: dict = None):
    """Verifies RS256 user JWT locally via JWKS without any shared SECRET_KEY."""
    claims = _decode_rs256_token(token, get_jwt_audience(), jwks_override=jwks_override)
    if not claims or claims.get('token_type', 'user') != 'user':
        return None
    return claims


def verify_service_jwt(token: str, jwks_override: dict = None):
    """Verifies RS256 Service JWT locally via JWKS."""
    claims = _decode_rs256_token(token, get_service_audience(), jwks_override=jwks_override)
    if not claims or claims.get('token_type') != 'service':
        return None
    return claims


def verify_webhook_hmac(raw_body: bytes, signature_header: str, secret_override: str = None) -> bool:
    """Constant-time HMAC-SHA256 verification for external social webhooks."""
    secret = (secret_override if secret_override is not None else get_webhook_hmac_secret()).strip()
    if not secret:
        return False
    sig = (signature_header or '').strip()
    if not sig:
        return False
    if sig.lower().startswith('sha256='):
        sig = sig.split('=', 1)[1].strip()
    expected = hmac.new(secret.encode('utf-8'), raw_body or b'', hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.lower(), sig.lower())


def bind_request_context():
    g.correlation_id = (request.headers.get('X-Correlation-ID') or '').strip() or uuid.uuid4().hex
    g.tenant_id = None
    g.idempotency_key = (request.headers.get('Idempotency-Key') or request.headers.get('idempotency-key') or '').strip()


def require_marketing_roles(*allowed_roles):
    """Re-verifies RS256 JWT via JWKS and enforces RBAC inside marketing-growth."""
    allowed = {r for r in (normalize_role(x) for x in (allowed_roles or MARKETING_READ_ROLES)) if r}

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            bind_request_context()
            auth = (request.headers.get('Authorization') or '').strip()
            if not auth.startswith('Bearer '):
                return jsonify({'success': False, 'error': 'Authentication required (RS256 Bearer JWT)'}), 401
            claims = verify_user_jwt(auth.split(' ', 1)[1].strip())
            if not claims:
                return jsonify({'success': False, 'error': 'Invalid or expired RS256 JWT'}), 401
            tid = str(claims.get('tid') or '').strip()
            if not tid or tid.lower() == 'default':
                return jsonify({'success': False, 'error': 'RS256 JWT missing valid tid claim'}), 401
            g.tenant_id = tid
            role = normalize_role(claims.get('r') or '')
            g.user = {
                'id': str(claims.get('uid') or claims.get('sub') or ''),
                'username': str(claims.get('u') or ''),
                'role': role,
                'tenant_id': tid,
            }
            if not role or (role not in (ROLE_ADMIN, ROLE_PLATFORM_SUPER_ADMIN) and role not in allowed):
                return jsonify({'success': False, 'error': f'Forbidden role for marketing-growth: {role}'}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def require_service_token(required_scope: str):
    """Enforces RS256 Service JWT with required scope for internal service-to-service routes."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            bind_request_context()
            auth = (request.headers.get('Authorization') or '').strip()
            if not auth.startswith('Bearer '):
                return jsonify({'success': False, 'error': 'Service JWT required'}), 401
            claims = verify_service_jwt(auth.split(' ', 1)[1].strip())
            if not claims:
                return jsonify({'success': False, 'error': 'Invalid or expired Service JWT'}), 401
            scopes = claims.get('scopes') or []
            if required_scope and required_scope not in scopes:
                return jsonify({'success': False, 'error': f'Missing required scope: {required_scope}'}), 403
            svc_tid = str(claims.get('tid') or '').strip()
            if not svc_tid or svc_tid.lower() == 'default':
                return jsonify({'success': False, 'error': 'Service JWT missing valid tid claim'}), 403
            g.tenant_id = svc_tid
            g.service_claims = claims
            return fn(*args, **kwargs)
        return wrapper
    return decorator
