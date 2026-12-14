# services/security/mfa_totp.py
# Wave 38 (SEC6): Zero-Dependency RFC 6238 TOTP Engine & Salted Backup Codes (<= 220 LOC)

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

DEFAULT_TOTP_PERIOD = 30
DEFAULT_TOTP_DIGITS = 6
DEFAULT_TOTP_WINDOW = 1


def generate_totp_secret(num_bytes: int = 20) -> str:
    """Generates a 160-bit Base32 TOTP shared secret (RFC 4226 / RFC 6238)."""
    raw = secrets.token_bytes(max(20, int(num_bytes)))
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _decode_base32_secret(secret_b32: str) -> bytes:
    clean = "".join(str(secret_b32 or "").strip().upper().split())
    if not clean:
        raise ValueError("Empty TOTP secret")
    padded = clean + "=" * (-len(clean) % 8)
    return base64.b32decode(padded, casefold=True)


def compute_totp_for_step(secret_b32: str, time_step: int, digits: int = DEFAULT_TOTP_DIGITS) -> str:
    """Computes RFC 6238 HMAC-SHA1 OTP code for a specific integer time counter."""
    key = _decode_base32_secret(secret_b32)
    msg = struct.pack(">Q", int(time_step))
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** int(digits))
    return str(code_int).zfill(int(digits))


def generate_totp_code(secret_b32: str, for_time: int = None, period: int = DEFAULT_TOTP_PERIOD, digits: int = DEFAULT_TOTP_DIGITS) -> tuple:
    """Returns (otp_code, time_step) for current or provided Unix timestamp."""
    ts = int(time.time()) if for_time is None else int(for_time)
    step = ts // int(period)
    return compute_totp_for_step(secret_b32, step, digits=digits), step


def verify_totp_code(
    secret_b32: str,
    code: str,
    *,
    last_used_step: int = None,
    window: int = DEFAULT_TOTP_WINDOW,
    for_time: int = None,
    period: int = DEFAULT_TOTP_PERIOD,
    digits: int = DEFAULT_TOTP_DIGITS,
):
    """Verifies a TOTP code within +/-window steps and enforces strictly increasing step Replay Guard."""
    cleaned = "".join(ch for ch in str(code or "").strip() if ch.isdigit())
    if len(cleaned) != int(digits):
        return None
    ts = int(time.time()) if for_time is None else int(for_time)
    base_step = ts // int(period)
    for delta in range(-int(window), int(window) + 1):
        candidate_step = base_step + delta
        if candidate_step < 0:
            continue
        if last_used_step is not None and candidate_step <= int(last_used_step):
            continue
        expected = compute_totp_for_step(secret_b32, candidate_step, digits=digits)
        if hmac.compare_digest(cleaned, expected):
            return candidate_step
    return None


def build_otpauth_uri(secret_b32: str, username: str, issuer: str = "Little Princesses ERP") -> str:
    """Builds standard otpauth://totp/... provisioning URI compatible with Authenticator apps."""
    label = quote(f"{issuer}:{username}")
    iss = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret_b32}&issuer={iss}&algorithm=SHA1&digits={DEFAULT_TOTP_DIGITS}&period={DEFAULT_TOTP_PERIOD}"


def _hash_backup_code(normalized_code: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", normalized_code.encode("utf-8"), bytes.fromhex(salt_hex), 60000)
    return f"pbkdf2:{salt_hex}:{dk.hex()}"


def generate_backup_codes(count: int = 8) -> tuple:
    """Returns (plaintext_codes, stored_hash_entries) for one-time MFA recovery."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    plain_codes, hashed_entries = [], []
    for _ in range(int(count)):
        raw = "".join(secrets.choice(alphabet) for _ in range(8))
        formatted = f"{raw[:4]}-{raw[4:]}"
        salt_hex = secrets.token_hex(16)
        plain_codes.append(formatted)
        hashed_entries.append(_hash_backup_code(raw, salt_hex))
    return plain_codes, hashed_entries


def verify_and_consume_backup_code(code: str, stored_entries: list) -> tuple:
    """Verifies a recovery code in constant time; returns (matched, remaining_entries)."""
    norm = "".join(ch for ch in str(code or "").strip().upper() if ch.isalnum())
    entries = list(stored_entries or [])
    if len(norm) != 8 or not entries:
        return False, entries
    matched_idx = -1
    for idx, entry in enumerate(entries):
        parts = str(entry or "").split(":")
        if len(parts) != 3 or parts[0] != "pbkdf2":
            continue
        expected = _hash_backup_code(norm, parts[1])
        if hmac.compare_digest(expected, str(entry)):
            matched_idx = idx
    if matched_idx < 0:
        return False, entries
    remaining = entries[:matched_idx] + entries[matched_idx + 1:]
    return True, remaining
