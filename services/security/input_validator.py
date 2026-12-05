# services/security/input_validator.py
# Server-side input sanitization & strict phone/numeric validation
# Architectural Standards: Strictly < 220 lines per file

import re

_PHONE_RE = re.compile(r'^\+?[0-9]{7,15}$')
_SEP_RE = re.compile(r'[\s\-\(\)\.]+')
_ARABIC_DIGITS = str.maketrans('\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9', '01234567890123456789')
INVALID_PHONE_MSG = "رقم الهاتف غير صالح  يُسمح بالأرقام فقط (7 إلى 15 رقماً)"


def normalize_digits(val) -> str:
    """Converts Arabic-Indic and Persian digits to Western ASCII digits."""
    if val is None:
        return ''
    return str(val).translate(_ARABIC_DIGITS)


def canonical_phone_key(val) -> str:
    """Returns a canonical comparison key unifying local/international phone formats."""
    cleaned = _SEP_RE.sub('', normalize_digits(val).strip())
    if not cleaned:
        return ''
    if cleaned.startswith('+'):
        cleaned = cleaned[1:]
    elif cleaned.startswith('00'):
        cleaned = cleaned[2:]
    if cleaned.startswith('967') and len(cleaned) in (11, 12):
        cleaned = cleaned[3:]
    if cleaned.startswith('0') and len(cleaned) == 10 and cleaned[1] == '7':
        cleaned = cleaned[1:]
    return cleaned


def validate_phone(val, required: bool = False) -> str:
    r"""
    Normalizes Arabic/Persian digits, strips formatting separators, converts leading 00 -> +,
    and validates phone against ^\+?[0-9]{7,15}$.
    """
    cleaned = _SEP_RE.sub('', normalize_digits(val).strip())
    if cleaned.startswith('00') and len(cleaned) > 9:
        cleaned = '+' + cleaned[2:]
    if not cleaned:
        if required:
            raise ValueError(INVALID_PHONE_MSG)
        return ''
    if not _PHONE_RE.fullmatch(cleaned):
        raise ValueError(INVALID_PHONE_MSG)
    return cleaned

_FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


def sanitize_spreadsheet_cell(val):
    """Prevents CSV/Excel Formula Injection (CWE-1236) by neutralizing dangerous leading chars."""
    if val is None or isinstance(val, (int, float, bool)):
        return val
    text = str(val)
    stripped = text.lstrip(' ')
    if stripped and stripped[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def sanitize_spreadsheet_row(row):
    """Applies Formula Injection neutralization to every cell in a dict or sequence row."""
    if isinstance(row, dict):
        return {k: sanitize_spreadsheet_cell(v) for k, v in row.items()}
    return [sanitize_spreadsheet_cell(v) for v in row]
