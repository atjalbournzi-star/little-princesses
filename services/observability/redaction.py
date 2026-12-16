# services/observability/redaction.py
# Central PII & Secret Masking Engine for Structured Logs, Exceptions & Alerts
# Architectural Standards: Strictly <= 220 lines per file

import logging
import re
from typing import Any

REDACTED = "[REDACTED]"

SENSITIVE_KEY_TOKENS = (
    "password", "passwd", "pwd", "secret", "token", "jwt", "authorization",
    "api_key", "apikey", "hmac", "signature", "private_key", "database_url",
    "dsn", "card_number", "card_no", "credit_card", "pan", "cvv", "cvc",
    "iban", "phone", "mobile", "national_id", "ssn", "cookie", "set-cookie",
    "mfa_secret", "totp", "otp_code", "backup_code", "recovery_code", "mfa_token",
)

_RE_DB_URI = re.compile(r"postgres(?:ql)?://[^\s'\"`]+", re.IGNORECASE)
_RE_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_RE_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_RE_INLINE_SECRET = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|api_key|apikey|token|access_token|refresh_token|"
    r"authorization|hmac_secret|database_url|cvv|cvc)\b(\s*[:=]\s*)(['\"]?)([^\s'\",;}{]+)\3"
)
_RE_CARD_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_RE_PHONE_LABELED = re.compile(r"(?i)\b(phone|mobile|tel)\b(\s*[:=]\s*)(['\"]?)(\+?\d[\d\s\-]{7,15})\3")
_RE_OTPAUTH = re.compile(r"otpauth://[^\s'\"`]+", re.IGNORECASE)
_RE_ENC_PII = re.compile(r"enc:v1:[A-Za-z0-9_-]+:[A-Za-z0-9_=-]+")

_STANDARD_RECORD_ATTRS = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName", "processName",
    "process", "message", "asctime", "taskName",
})


def _passes_luhn(digits: str) -> bool:
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _mask_card_match(match: re.Match) -> str:
    raw = match.group(0)
    digits = re.sub(r"[^\d]", "", raw)
    if _passes_luhn(digits):
        return "[REDACTED_CARD]"
    return raw


def is_sensitive_key(key: Any) -> bool:
    k = str(key or "").strip().lower()
    if not k:
        return False
    return any(tok in k for tok in SENSITIVE_KEY_TOKENS)


def redact_text(text: Any) -> str:
    if text is None:
        return ""
    s = str(text)
    if not s:
        return s
    s = _RE_DB_URI.sub("postgresql://[REDACTED_DSN]", s)
    s = _RE_JWT.sub("[REDACTED_JWT]", s)
    s = _RE_BEARER.sub("Bearer [REDACTED_TOKEN]", s)
    s = _RE_INLINE_SECRET.sub(r"\1\2[REDACTED]", s)
    s = _RE_PHONE_LABELED.sub(r"\1\2[REDACTED_PHONE]", s)
    s = _RE_OTPAUTH.sub("otpauth://[REDACTED_MFA_URI]", s)
    s = _RE_ENC_PII.sub("[REDACTED_ENC_PII]", s)
    s = _RE_CARD_CANDIDATE.sub(_mask_card_match, s)
    return s


def redact_value(obj: Any, _depth: int = 0) -> Any:
    if _depth > 6:
        return "[TRUNCATED]"
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if is_sensitive_key(k):
                out[str(k)] = REDACTED
            else:
                out[str(k)] = redact_value(v, _depth + 1)
        return out
    if isinstance(obj, (list, tuple, set)):
        return [redact_value(item, _depth + 1) for item in obj]
    return redact_text(obj)


class PIIRedactionFilter(logging.Filter):
    """Logging filter that redacts secrets/PII from messages, args, and extras."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            record.msg = redact_text(rendered)
            record.args = ()
        except Exception:
            record.msg = redact_text(record.msg)
            record.args = ()
        if record.exc_text:
            record.exc_text = redact_text(record.exc_text)
        for key in list(record.__dict__.keys()):
            if key in _STANDARD_RECORD_ATTRS:
                continue
            val = record.__dict__.get(key)
            if is_sensitive_key(key):
                record.__dict__[key] = REDACTED
            else:
                record.__dict__[key] = redact_value(val)
        return True
