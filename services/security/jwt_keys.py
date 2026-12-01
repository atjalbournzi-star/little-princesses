# services/security/jwt_keys.py
# Asymmetric RSA-2048 Key Management & RFC 7517 JWKS Document Builder
# Architectural Standards: Strictly <= 220 lines per file

import base64
import hashlib
import os
import threading
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

_LOCK = threading.RLock()
_CACHED_KEYS = None


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8 or 1, byteorder='big')
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _default_dev_key_path() -> str:
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(root, '.keys', 'erp_rs256_private.pem')


def _load_or_create_private_key():
    pem_env = (os.environ.get('JWT_PRIVATE_KEY_PEM') or '').strip()
    if pem_env:
        normalized = pem_env.replace('\\n', '\n').encode('utf-8')
        return serialization.load_pem_private_key(normalized, password=None)

    key_path = (os.environ.get('JWT_PRIVATE_KEY_PATH') or '').strip() or _default_dev_key_path()
    if os.path.isfile(key_path):
        with open(key_path, 'rb') as f:
            return serialization.load_pem_private_key(f.read(), password=None)

    priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    try:
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        pem_bytes = priv_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        with open(key_path, 'wb') as f:
            f.write(pem_bytes)
    except OSError:
        pass
    return priv_key


def _ensure_keys() -> dict:
    global _CACHED_KEYS
    with _LOCK:
        if _CACHED_KEYS is not None:
            return _CACHED_KEYS

        priv = _load_or_create_private_key()
        pub = priv.public_key()
        priv_pem = priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode('utf-8')
        pub_pem = pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode('utf-8')

        nums = pub.public_numbers()
        n_b64 = _b64url_uint(nums.n)
        e_b64 = _b64url_uint(nums.e)
        kid = hashlib.sha256(f"{n_b64}.{e_b64}".encode('ascii')).hexdigest()[:16]

        _CACHED_KEYS = {
            'kid': kid,
            'private_pem': priv_pem,
            'public_pem': pub_pem,
            'jwk': {
                'kty': 'RSA',
                'use': 'sig',
                'alg': 'RS256',
                'kid': kid,
                'n': n_b64,
                'e': e_b64,
            },
        }
        return _CACHED_KEYS


def get_key_id() -> str:
    return _ensure_keys()['kid']


def get_private_key_pem() -> str:
    return _ensure_keys()['private_pem']


def get_public_key_pem() -> str:
    return _ensure_keys()['public_pem']


def get_jwks_document() -> dict:
    """Returns RFC 7517 JWKS payload for satellite services to verify JWTs locally."""
    return {'keys': [_ensure_keys()['jwk']]}


def reset_key_cache():
    global _CACHED_KEYS
    with _LOCK:
        _CACHED_KEYS = None
