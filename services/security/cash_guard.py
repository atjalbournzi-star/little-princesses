# services/security/cash_guard.py
# Real-Time Negative Cash & Bank Balance Guard (Decimal 0.0001, Row-Locked FOR UPDATE)

from decimal import Decimal, ROUND_HALF_UP

_DEC_0 = Decimal("0.0000")
_DEC_4 = Decimal("0.0001")


def _to_dec(val):
    return Decimal(str(val if val not in (None, "") else 0)).quantize(_DEC_4, rounding=ROUND_HALF_UP)


def assert_sufficient_cash_balance(cur, account_id, amount_base):
    """يمنع الرصيد السالب في حسابات الصناديق والبنوك (101% / 102%) مع قفل صف الحساب"""
    amt = _to_dec(amount_base)
    if not cur or not account_id or amt <= _DEC_0:
        return
    cur.execute(
        """
        SELECT id, account_code, account_name, account_category,
               COALESCE(current_balance, 0) AS current_balance, is_group
        FROM public.chart_of_accounts
        WHERE id = %s OR account_code = %s
        LIMIT 1 FOR UPDATE;
        """,
        (str(account_id), str(account_id)),
    )
    acc = cur.fetchone()
    if not acc or acc.get("is_group"):
        return
    code = str(acc.get("account_code") or "").strip()
    cat = str(acc.get("account_category") or "").strip().lower()
    if not (code.startswith(("101", "102")) or "cash" in cat or "bank" in cat):
        return
    avail = _to_dec(acc.get("current_balance"))
    if avail < amt:
        raise ValueError(
            f"رصيد غير كافٍ في الحساب [{code} - {acc.get('account_name')}]: "
            f"المتاح ({avail:,.4f}) أقل من المطلوب صرفه ({amt:,.4f})  يُمنع الرصيد السالب للخزينة."
        )