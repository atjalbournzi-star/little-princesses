# services/marketing-growth/decimal_utils.py
# Isolated Decimal Quantization Helpers for marketing-growth Microservice

from decimal import Decimal, ROUND_HALF_UP
from repository import _to_decimal

DEC_4 = Decimal('0.0001')
DEC_2 = Decimal('0.01')


def quantize_4(val) -> Decimal:
    return _to_decimal(val, '0').quantize(DEC_4, rounding=ROUND_HALF_UP)


def quantize_2(val) -> Decimal:
    return _to_decimal(val, '0').quantize(DEC_2, rounding=ROUND_HALF_UP)
