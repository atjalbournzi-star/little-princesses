# services/security/token_auth.py
# Asymmetric RS256 JWT Authentication with Kid Rotation, Token Version & MFA Challenge Tokens (<= 220 LOC)

import os
import secrets
import time
import uuid
import jwt
from dotenv import load_dotenv
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from .jwt_keys import (
    get_key_id, get_private_key_pem, get_public_key_by_kid,
    get_jwks_document, rotate_signing_key,
)

load_dotenv()

_FALLBACK_RUNTIME_SECRET = secrets.token_hex(32)
TOKEN_SALT = "lp-erp-auth-v1"
DEFAULT_MAX_AGE_SECONDS = 7 * 24 * 3600
DEFAULT_SERVICE_TTL_SECONDS = 300
DEFAULT_MFA_CHALLENGE_TTL = 300
JWT_ALGORITHM = "RS256"
JWT_ISSUER = (os.environ.get("JWT_ISSUER") or "erp-core").strip()
JWT_AUDIENCE = (os.environ.get("JWT_AUDIENCE") or "erp-platform").strip()


def _get_legacy_secret_key() -> str:
    key = (os.environ.get("SECRET_KEY") or "").strip()
    return key if key and len(key) >= 16 else _FALLBACK_RUNTIME_SECRET


def _get_legacy_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_get_legacy_secret_key(), salt=TOKEN_SALT)


def _allow_legacy_tokens() -> bool:
    return (os.environ.get("ALLOW_LEGACY_TOKENS") or "true").strip().lower() != "false"


def _sign_rs256(claims: dict) -> str:
    return jwt.encode(
        claims,
        get_private_key_pem(),
        algorithm=JWT_ALGORITHM,
        headers={"kid": get_key_id(), "typ": "JWT"},
    )


def generate_auth_token(user_dict: dict, max_age: int = DEFAULT_MAX_AGE_SECONDS) -> str:
    """Issues an Asymmetric RS256 JWT carrying jti and token_version (ver) signed with active kid."""
    now = int(time.time())
    uid = str(user_dict.get("id") or "")
    username = str(user_dict.get("username") or "")
    role = str(user_dict.get("role") or "data_entry")
    tenant_id = str(user_dict.get("tenant_id") or os.environ.get("DEFAULT_TENANT_ID") or "TENANT-01").strip()
    tok_ver = int(user_dict.get("token_version") or 1)
    claims = {
        "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "sub": uid or username,
        "uid": uid, "u": username, "r": role, "tid": tenant_id,
        "ver": tok_ver, "token_type": "user",
        "iat": now, "exp": now + int(max_age or DEFAULT_MAX_AGE_SECONDS),
        "jti": uuid.uuid4().hex,
    }
    return _sign_rs256(claims)


def generate_mfa_challenge_token(user_dict: dict, max_age: int = DEFAULT_MFA_CHALLENGE_TTL) -> str:
    """Issues a short-lived scoped MFA challenge JWT rejected on all standard ERP endpoints."""
    now = int(time.time())
    uid = str(user_dict.get("id") or "")
    username = str(user_dict.get("username") or "")
    tenant_id = str(user_dict.get("tenant_id") or os.environ.get("DEFAULT_TENANT_ID") or "TENANT-01").strip()
    claims = {
        "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "sub": uid or username,
        "uid": uid, "u": username, "tid": tenant_id,
        "ver": int(user_dict.get("token_version") or 1),
        "token_type": "mfa_challenge", "scope": "mfa_verify",
        "iat": now, "exp": now + int(max_age or DEFAULT_MFA_CHALLENGE_TTL),
        "jti": uuid.uuid4().hex,
    }
    return _sign_rs256(claims)


def generate_service_token(
    service_name: str,
    scopes: list,
    audience: str = "erp-core",
    ttl_seconds: int = DEFAULT_SERVICE_TTL_SECONDS,
    tenant_id: str = None,
) -> str:
    """Issues a short-lived RS256 Service JWT with signed tid claim for S2S calls."""
    now = int(time.time())
    svc = str(service_name or "internal-service").strip()
    tid = str(tenant_id or os.environ.get("DEFAULT_TENANT_ID") or "TENANT-01").strip()
    claims = {
        "iss": JWT_ISSUER, "aud": audience, "sub": f"svc:{svc}",
        "svc": svc, "tid": tid, "scopes": list(scopes or []),
        "token_type": "service",
        "iat": now, "exp": now + int(ttl_seconds or DEFAULT_SERVICE_TTL_SECONDS),
        "jti": uuid.uuid4().hex,
    }
    return _sign_rs256(claims)


def _verify_rs256_jwt(token: str, expected_audience: str = JWT_AUDIENCE):
    try:
        hdr = jwt.get_unverified_header(token)
        if str(hdr.get("alg") or "") != JWT_ALGORITHM:
            return None
        pub_pem = get_public_key_by_kid(hdr.get("kid"))
        if not pub_pem:
            return None
        return jwt.decode(
            token, pub_pem, algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER, audience=expected_audience, leeway=60,
            options={"require": ["exp", "iat", "sub"]},
        )
    except Exception:
        return None


def verify_auth_token(token: str, max_age: int = DEFAULT_MAX_AGE_SECONDS):
    """Verifies RS256 user JWT via kid-resolved public key; blocks mfa_challenge & service tokens."""
    if not token or not isinstance(token, str):
        return None
    token = token.strip()
    if not token:
        return None
    if token.count(".") == 2:
        claims = _verify_rs256_jwt(token, expected_audience=JWT_AUDIENCE)
        if isinstance(claims, dict) and claims.get("token_type", "user") == "user":
            if claims.get("uid") or claims.get("u"):
                return claims
        return None
    if not _allow_legacy_tokens():
        return None
    try:
        data = _get_legacy_serializer().loads(token, max_age=max_age)
        return data if isinstance(data, dict) and (data.get("uid") or data.get("u")) else None
    except (SignatureExpired, BadSignature, Exception):
        return None


def verify_mfa_challenge_token(token: str):
    """Verifies a short-lived scoped MFA challenge JWT strictly for /api/auth/mfa/verify."""
    if not token or not isinstance(token, str) or token.count(".") != 2:
        return None
    claims = _verify_rs256_jwt(token.strip(), expected_audience=JWT_AUDIENCE)
    if not isinstance(claims, dict):
        return None
    if claims.get("token_type") != "mfa_challenge" or claims.get("scope") != "mfa_verify":
        return None
    return claims if (claims.get("uid") or claims.get("u")) else None


def verify_service_token(token: str, required_scope: str = None, expected_audience: str = "erp-core"):
    """Verifies an RS256 Service JWT and optionally enforces a required scope."""
    if not token or not isinstance(token, str) or token.count(".") != 2:
        return None
    claims = _verify_rs256_jwt(token.strip(), expected_audience=expected_audience)
    if not isinstance(claims, dict) or claims.get("token_type") != "service":
        return None
    tid = str(claims.get("tid") or "").strip()
    if not tid or tid.lower() == "default":
        return None
    if required_scope and required_scope not in (claims.get("scopes") or []):
        return None
    return claims


__all__ = [
    "generate_auth_token", "verify_auth_token",
    "generate_mfa_challenge_token", "verify_mfa_challenge_token",
    "generate_service_token", "verify_service_token",
    "get_jwks_document", "rotate_signing_key",
]
