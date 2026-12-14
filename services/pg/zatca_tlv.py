"""
services/pg/zatca_tlv.py
ZATCA Phase 1 (Fatoora) TLV Base64 QR Payload Encoder & Decoder (Pure Python, Zero External Deps)
Tags:
  1 = Seller Name (UTF-8)
  2 = VAT Registration Number (15 digits for KSA)
  3 = Invoice Timestamp (ISO-8601, e.g. 2026-12-14T16:30:00Z)
  4 = Invoice Total with VAT (2 decimal places)
  5 = VAT Total (2 decimal places)
"""

import base64
from decimal import Decimal, ROUND_HALF_UP


def _fmt_amount(val) -> str:
    try:
        d = Decimal(str(val if val is not None else "0"))
    except Exception:
        d = Decimal("0")
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _tlv_bytes(tag: int, value: str) -> bytes:
    raw = str(value or "").encode("utf-8")
    if len(raw) > 255:
        raw = raw[:255]
    return bytes([tag, len(raw)]) + raw


def encode_zatca_tlv(
    seller_name: str,
    vat_number: str,
    timestamp_iso: str,
    total_with_vat,
    vat_amount,
) -> str:
    """Encode the 5 mandatory ZATCA Phase 1 invoice fields into a TLV Base64 string."""
    payload = b"".join([
        _tlv_bytes(1, (seller_name or "").strip()),
        _tlv_bytes(2, (vat_number or "").strip()),
        _tlv_bytes(3, (timestamp_iso or "").strip()),
        _tlv_bytes(4, _fmt_amount(total_with_vat)),
        _tlv_bytes(5, _fmt_amount(vat_amount)),
    ])
    return base64.b64encode(payload).decode("ascii")


def decode_zatca_tlv(b64_payload: str) -> dict:
    """Decode a ZATCA Phase 1 TLV Base64 string back into tagged UTF-8 fields."""
    data = base64.b64decode(b64_payload.encode("ascii"))
    idx = 0
    fields = {}
    while idx + 2 <= len(data):
        tag = data[idx]
        length = data[idx + 1]
        idx += 2
        val = data[idx : idx + length].decode("utf-8")
        idx += length
        fields[tag] = val
    return {
        "seller_name": fields.get(1, ""),
        "vat_number": fields.get(2, ""),
        "timestamp": fields.get(3, ""),
        "total_with_vat": fields.get(4, ""),
        "vat_amount": fields.get(5, ""),
    }
