# services/pg/decimal_math.py
# Exact Decimal arithmetic, residual-safe allocation & dynamic base currency resolver

from decimal import Decimal, ROUND_HALF_UP

DEC_0 = Decimal("0.0000")
DEC_4 = Decimal("0.0001")
DEC_6 = Decimal("0.000001")


def to_dec(val, quantum=DEC_4):
    if val is None or val == "":
        return Decimal("0").quantize(quantum, rounding=ROUND_HALF_UP)
    if isinstance(val, Decimal):
        return val.quantize(quantum, rounding=ROUND_HALF_UP)
    try:
        s = str(val).strip().replace(",", "")
        return Decimal(s).quantize(quantum, rounding=ROUND_HALF_UP) if s else Decimal("0").quantize(quantum, rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0").quantize(quantum, rounding=ROUND_HALF_UP)


def allocate_exact(total, weights, quantum=DEC_4):
    """Proportionally distributes total across weights with zero rounding drift."""
    tot = to_dec(total, quantum)
    w_list = [max(DEC_0, to_dec(w, quantum)) for w in (weights or [])]
    if not w_list:
        return []
    w_sum = sum(w_list, DEC_0)
    if w_sum <= DEC_0:
        w_list = [Decimal("1.0000")] * len(w_list)
        w_sum = Decimal(len(w_list))
    shares = [((tot * w) / w_sum).quantize(quantum, rounding=ROUND_HALF_UP) for w in w_list]
    diff = (tot - sum(shares, DEC_0)).quantize(quantum, rounding=ROUND_HALF_UP)
    if diff != DEC_0:
        for idx in range(len(shares) - 1, -1, -1):
            if w_list[idx] > DEC_0:
                shares[idx] = (shares[idx] + diff).quantize(quantum, rounding=ROUND_HALF_UP)
                break
    return shares


def resolve_base_currency(cur):
    """Resolves the active base currency dynamically from public.currencies."""
    if cur is not None:
        try:
            cur.execute("SELECT code FROM public.currencies WHERE is_base = TRUE AND is_active = TRUE ORDER BY code ASC LIMIT 1;")
            row = cur.fetchone()
            if row and row.get("code"):
                return str(row["code"]).strip().upper()
            cur.execute("SELECT code FROM public.currencies WHERE is_base = TRUE ORDER BY code ASC LIMIT 1;")
            row = cur.fetchone()
            if row and row.get("code"):
                return str(row["code"]).strip().upper()
        except Exception:
            pass
    raise ValueError("تعذر تحديد العملة الأساسية من جدول العملات (currencies WHERE is_base = TRUE)")


def require_account(default_id, label):
    if default_id:
        return default_id
    raise ValueError(f"تعذر تحديد حساب {label} من دليل الحسابات")
