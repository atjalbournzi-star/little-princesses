# services/zatca/zatca_vault.py
# Wave ECO1A: Fail-Closed AES-256-GCM Credential Vault for ZATCA Private Keys & CSIDs (<= 220L)

import base64
import hashlib
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SEAL_PREFIX = "zv1:"
STRICT_ENVS = frozenset(("simulation", "production"))
VALID_ENVS = frozenset(("mock", "sandbox", "simulation", "production"))
_NONPROD_EPHEMERAL_KEY = secrets.token_bytes(32)


def normalize_zatca_env(environment: str | None = None) -> str:
    env = str(environment or os.environ.get("ZATCA_GATEWAY_MODE") or "sandbox").strip().lower()
    if env not in VALID_ENVS:
        raise ValueError(f"Unsupported ZATCA environment: {env}")
    return env


def resolve_vault_key(environment: str = "sandbox") -> bytes:
    """Resolves 32-byte AES-256 key. Fails closed in simulation/production if dedicated key is absent."""
    env = normalize_zatca_env(environment)
    dedicated = (os.environ.get("ZATCA_KEY_ENCRYPTION_KEY") or "").strip()
    if env in STRICT_ENVS:
        if len(dedicated) < 16:
            raise RuntimeError("ZATCA_KEY_ENCRYPTION_KEY (>=16 chars) is mandatory for simulation/production.")
        return hashlib.sha256(f"lp-zatca-vault-v1:{dedicated}".encode()).digest()
    material = dedicated or (os.environ.get("PII_ENCRYPTION_KEY") or os.environ.get("SECRET_KEY") or "").strip()
    if not material:
        return _NONPROD_EPHEMERAL_KEY
    return hashlib.sha256(f"lp-zatca-vault-v1:{material}".encode()).digest()


def _build_aad(tenant_id: str, purpose: str, environment: str) -> bytes:
    tid = str(tenant_id or "").strip()
    if not tid:
        raise ValueError("tenant_id is required for ZATCA vault operations.")
    return f"{tid}|{normalize_zatca_env(environment)}|{str(purpose).strip()}".encode()


def is_sealed_zatca_blob(value) -> bool:
    return isinstance(value, str) and value.startswith(SEAL_PREFIX) and len(value) > len(SEAL_PREFIX) + 16


def seal_zatca_secret(plaintext: str, *, tenant_id: str, purpose: str, environment: str = "sandbox") -> str:
    """Encrypts a UTF-8 ZATCA key or CSID secret with AES-256-GCM bound to tenant+env+purpose AAD."""
    if not isinstance(plaintext, str) or not plaintext:
        raise ValueError("Plaintext secret must be a non-empty string.")
    key = resolve_vault_key(environment)
    nonce = secrets.token_bytes(12)
    aad = _build_aad(tenant_id, purpose, environment)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), aad)
    return SEAL_PREFIX + base64.b64encode(nonce + ct).decode("ascii")


def unseal_zatca_secret(blob: str, *, tenant_id: str, purpose: str, environment: str = "sandbox") -> str:
    """Decrypts a zv1: AES-256-GCM blob verifying tenant+env+purpose AAD integrity."""
    if not is_sealed_zatca_blob(blob):
        raise ValueError("Invalid sealed ZATCA vault payload.")
    raw = base64.b64decode(blob[len(SEAL_PREFIX):])
    if len(raw) < 29:
        raise ValueError("Truncated sealed ZATCA vault payload.")
    key = resolve_vault_key(environment)
    aad = _build_aad(tenant_id, purpose, environment)
    return AESGCM(key).decrypt(raw[:12], raw[12:], aad).decode("utf-8")
