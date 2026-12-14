# services/security/jwt_keys.py
# Asymmetric RSA-2048 Keyring Management, Kid Rotation & RFC 7517 JWKS Builder (<= 220 LOC)

import base64
import hashlib
import json
import os
import threading
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

_LOCK = threading.RLock()
_CACHED_RING = None


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8 or 1, byteorder="big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _default_dev_key_path() -> str:
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(root, ".keys", "erp_rs256_private.pem")


def _build_entry_from_public(pub, priv_pem: str = None, forced_kid: str = None) -> dict:
    pub_pem = pub.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    nums = pub.public_numbers()
    n_b64, e_b64 = _b64url_uint(nums.n), _b64url_uint(nums.e)
    kid = str(forced_kid or "").strip() or hashlib.sha256(f"{n_b64}.{e_b64}".encode("ascii")).hexdigest()[:16]
    return {
        "kid": kid,
        "private_pem": priv_pem,
        "public_pem": pub_pem,
        "jwk": {"kty": "RSA", "use": "sig", "alg": "RS256", "kid": kid, "n": n_b64, "e": e_b64},
    }


def _build_entry_from_private(priv, forced_kid: str = None) -> dict:
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    return _build_entry_from_public(priv.public_key(), priv_pem=priv_pem, forced_kid=forced_kid)


def _load_or_create_private_key():
    pem_env = (os.environ.get("JWT_PRIVATE_KEY_PEM") or "").strip()
    if pem_env:
        return serialization.load_pem_private_key(pem_env.replace("\\n", "\n").encode("utf-8"), password=None)
    key_path = (os.environ.get("JWT_PRIVATE_KEY_PATH") or "").strip() or _default_dev_key_path()
    if os.path.isfile(key_path):
        with open(key_path, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)
    priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    try:
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        pem_bytes = priv_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        with open(key_path, "wb") as f:
            f.write(pem_bytes)
    except OSError:
        pass
    return priv_key


def _load_env_keyring_entries() -> tuple:
    raw_json = (os.environ.get("JWT_SIGNING_KEYS") or "").strip()
    if not raw_json:
        return None, {}
    parsed = json.loads(raw_json)
    if not isinstance(parsed, list) or not parsed:
        return None, {}
    active, by_kid = None, {}
    for item in parsed:
        if not isinstance(item, dict):
            continue
        fkid = item.get("kid")
        if item.get("private_pem"):
            priv = serialization.load_pem_private_key(str(item["private_pem"]).replace("\\n", "\n").encode("utf-8"), password=None)
            entry = _build_entry_from_private(priv, forced_kid=fkid)
        elif item.get("public_pem"):
            pub = serialization.load_pem_public_key(str(item["public_pem"]).replace("\\n", "\n").encode("utf-8"))
            entry = _build_entry_from_public(pub, forced_kid=fkid)
        else:
            continue
        by_kid[entry["kid"]] = entry
        if item.get("active") or (active is None and entry.get("private_pem")):
            active = entry
    return active, by_kid


def _ensure_ring() -> dict:
    global _CACHED_RING
    with _LOCK:
        if _CACHED_RING is not None:
            return _CACHED_RING
        active, by_kid = _load_env_keyring_entries()
        if active is None:
            active = _build_entry_from_private(_load_or_create_private_key())
            by_kid[active["kid"]] = active
        prev_pems = (os.environ.get("JWT_PREVIOUS_PUBLIC_KEYS_PEM") or "").strip()
        if prev_pems:
            for chunk in prev_pems.replace("\\n", "\n").split("-----END PUBLIC KEY-----"):
                chunk = chunk.strip()
                if "-----BEGIN PUBLIC KEY-----" in chunk:
                    pub = serialization.load_pem_public_key(f"{chunk}\n-----END PUBLIC KEY-----\n".encode("utf-8"))
                    entry = _build_entry_from_public(pub)
                    by_kid.setdefault(entry["kid"], entry)
        _CACHED_RING = {"active": active, "by_kid": by_kid}
        return _CACHED_RING


def get_key_id() -> str:
    return _ensure_ring()["active"]["kid"]


def get_private_key_pem() -> str:
    return _ensure_ring()["active"]["private_pem"]


def get_public_key_pem() -> str:
    return _ensure_ring()["active"]["public_pem"]


def get_public_key_by_kid(kid: str = None):
    """Resolves public PEM for a given JWT kid; rejects unknown non-empty kids."""
    ring = _ensure_ring()
    if not kid:
        return ring["active"]["public_pem"]
    entry = ring["by_kid"].get(str(kid).strip())
    return entry["public_pem"] if entry else None


def get_jwks_document() -> dict:
    """Returns RFC 7517 JWKS document containing active + retained verification public keys."""
    ring = _ensure_ring()
    active_kid = ring["active"]["kid"]
    keys = [ring["active"]["jwk"]]
    for kid, entry in ring["by_kid"].items():
        if kid != active_kid:
            keys.append(entry["jwk"])
    return {"keys": keys}


def rotate_signing_key(new_private_pem: str = None, forced_kid: str = None) -> dict:
    """Rotates active RS256 signing key while retaining previous public keys in JWKS for seamless verification."""
    global _CACHED_RING
    with _LOCK:
        ring = _ensure_ring()
        old_kid = ring["active"]["kid"]
        if new_private_pem:
            priv = serialization.load_pem_private_key(str(new_private_pem).replace("\\n", "\n").encode("utf-8"), password=None)
        else:
            priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        new_entry = _build_entry_from_private(priv, forced_kid=forced_kid)
        by_kid = {k: {**v, "private_pem": None} for k, v in ring["by_kid"].items()}
        by_kid[new_entry["kid"]] = new_entry
        _CACHED_RING = {"active": new_entry, "by_kid": by_kid}
        return {"previous_kid": old_kid, "active_kid": new_entry["kid"], "jwks_count": len(by_kid)}


def reset_key_cache():
    global _CACHED_RING
    with _LOCK:
        _CACHED_RING = None
