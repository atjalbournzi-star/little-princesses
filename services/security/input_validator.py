# services/security/input_validator.py
# Server-side input sanitization & strict phone/numeric validation
# Architectural Standards: Strictly < 220 lines per file

import re

_PHONE_RE = re.compile(r'^\+?[0-9]{7,15}$')
_ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
INVALID_PHONE_MSG = "رقم الهاتف غير صالح — يُسمح بالأرقام فقط (7 إلى 15 رقماً)"


def normalize_digits(val) -> str:
    """Converts Arabic-Indic and Persian digits to Western ASCII digits."""
    if val is None:
        return ''
    return str(val).translate(_ARABIC_DIGITS)


def validate_phone(val, required: bool = False) -> str:
    """
    Normalizes digits, strips whitespace, and validates phone against ^\\+?[0-9]{7,15}$.
    Raises ValueError (400 Bad Request via translate_shield_error) on invalid input.
    """
    cleaned = re.sub(r'\s+', '', normalize_digits(val).strip())
    if not cleaned:
        if required:
            raise ValueError(INVALID_PHONE_MSG)
        return ''
    if not _PHONE_RE.fullmatch(cleaned):
        raise ValueError(INVALID_PHONE_MSG)
    return cleaned
