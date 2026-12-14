# services/security/pii_crypto.py
# Wave 38 (SEC6): AES-256-GCM Envelope PII Encryption with Keyring Rotation & Blind Indexing (<= 220 LOC)

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PREFIX = "enc:v1:"
_LOCK = threading.RLock()
_RING_CACHE = None
_RUNTIME_FALLBACK_KEY = secrets.token_bytes(32)


def _derive_aes256_key(raw_material: str, label: str = "lp-pii-v1") -> bytes:
    val = str(raw_material or "").strip()
    if not val:
        return _RUNTIME_FALLBACK_KEY
    try:
        decoded = base64.urlsafe_b64decode(val + "=" * (-len(val) % 4))
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    return hashlib.sha256(f"{label}:{val}".encode("utf-8")).digest()


def _load_keyring() -> tuple:
    global _RING_CACHE
    with _LOCK:
        if _RING_CACHE is not None:
            return _RING_CACHE
        ring = {}
        active_kid = (os.environ.get("PII_ACTIVE_KEY_ID") or "").strip()
        raw_json = (os.environ.get("PII_ENCRYPTION_KEYS") or "").strip()
        if raw_json:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict) and parsed:
                for k, v in parsed.items():
                    kid = str(k).strip()
                    if kid and v:
                        ring[kid] = _derive_aes256_key(str(v), label=f"lp-pii:{kid}")
                if not active_kid or active_kid not in ring:
                    active_kid = next(iter(ring.keys()))
        if not ring:
            env_single = (os.environ.get("PII_ENCRYPTION_KEY") or os.environ.get("SECRET_KEY") or "").strip()
            active_kid = active_kid or "k1"
            ring[active_kid] = _derive_aes256_key(env_single, label=f"lp-pii:{active_kid}")
        _RING_CACHE = (active_kid, ring)
        return _RING_CACHE


def is_encrypted_pii(value) -> bool:
    return isinstance(value, str) and value.startswith(_PREFIX) and len(value.split(":")) == 4


def encrypt_pii(plaintext: str, aad: str = None) -> str:
    """Encrypts a sensitive UTF-8 string using AES-256-GCM with 96-bit random nonce and key ID."""
    if plaintext is None:
        return None
    raw = str(plaintext)
    if not raw:
        return ""
    active_kid, ring = _load_keyring()
    key = ring[active_kid]
    nonce = os.urandom(12)
    aad_bytes = aad.encode("utf-8") if aad else None
    ct = AESGCM(key).encrypt(nonce, raw.encode("utf-8"), aad_bytes)
    blob = base64.urlsafe_b64encode(nonce + ct).decode("ascii")
    return f"{_PREFIX}{active_kid}:{blob}"


def decrypt_pii(ciphertext: str, aad: str = None) -> str:
    """Decrypts an enc:v1:<kid>:<blob> AES-256-GCM payload using the keyring matching <kid>."""
    if ciphertext is None:
        return None
    token = str(ciphertext).strip()
    if not token:
        return ""
    if not is_encrypted_pii(token):
        raise ValueError("Invalid encrypted PII envelope format")
    _, _, kid, blob = token.split(":", 3)
    _, ring = _load_keyring()
    key = ring.get(kid)
    if key is None:
        raise ValueError(f"Unknown PII encryption key id: {kid}")
    raw = base64.urlsafe_b64decode(blob.encode("ascii"))
    if len(raw) < 28:
        raise ValueError("Truncated encrypted PII payload")
    nonce, ct = raw[:12], raw[12:]
    aad_bytes = aad.encode("utf-8") if aad else None
    return AESGCM(key).decrypt(nonce, ct, aad_bytes).decode("utf-8")


def blind_index_pii(value: str, scope: str = "pii") -> str:
    """Computes deterministic keyed HMAC-SHA256 blind index for exact-match lookup without plaintext storage."""
    norm = str(value or "").strip().lower()
    if not norm:
        return ""
    active_kid, ring = _load_keyring()
    key = ring[active_kid]
    return hmac.new(key, f"{scope}:{norm}".encode("utf-8"), hashlib.sha256).hexdigest()


def rotate_pii_key(new_kid: str = None, new_material: str = None) -> str:
    """Promotes a new AES-256 key to active in-process while keeping prior keys for decryption."""
    global _RING_CACHE
    with _LOCK:
        _, ring = _load_keyring()
        kid = str(new_kid or f"k{len(ring) + 1}").strip()
        key_bytes = _derive_aes256_key(new_material, label=f"lp-pii:{kid}") if new_material else secrets.token_bytes(32)
        new_ring = dict(ring)
        new_ring[kid] = key_bytes
        _RING_CACHE = (kid, new_ring)
        return kid


def reset_pii_key_cache():
    global _RING_CACHE
    with _LOCK:
        _RING_CACHE = None
