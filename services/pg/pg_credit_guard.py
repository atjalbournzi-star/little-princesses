# services/pg/pg_credit_guard.py
# Atomic Customer Credit Limit Guard (FOR UPDATE) & Party Credit Terms Management (<= 220 lines)

from decimal import Decimal, InvalidOperation
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, DEC_6, to_dec
from .pg_audit import log_audit_event, resolve_active_user_id

_SELECT_PARTY_SQL = {
    "customer": (
        "SELECT id, name, current_balance, credit_limit, payment_terms_days "
        "FROM public.customers WHERE id = %s LIMIT 1 FOR UPDATE;"
    ),
    "supplier": (
        "SELECT id, name, current_balance, credit_limit, payment_terms_days "
        "FROM public.suppliers WHERE id = %s LIMIT 1 FOR UPDATE;"
    ),
}
_UPDATE_PARTY_SQL = {
    "customer": (
        "UPDATE public.customers "
        "SET credit_limit = %s, payment_terms_days = %s, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = %s RETURNING id, name, current_balance, credit_limit, payment_terms_days;"
    ),
    "supplier": (
        "UPDATE public.suppliers "
        "SET credit_limit = %s, payment_terms_days = %s, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = %s RETURNING id, name, current_balance, credit_limit, payment_terms_days;"
    ),
}


def assert_customer_credit_limit(
    cur,
    customer_id,
    new_credit_base,
    existing_credit_base=DEC_0,
    check_current_balance=False,
):
    """Locks customer row FOR UPDATE and enforces (current_balance + net_added_credit) <= credit_limit."""
    cid = clean_str(customer_id)
    if not cid or cid == "CUST-GENERAL":
        return None
    added_dec = to_dec(new_credit_base)
    prev_dec = to_dec(existing_credit_base)
    delta_dec = to_dec(added_dec - prev_dec)
    if delta_dec <= DEC_0 and not (check_current_balance and added_dec > DEC_0):
        return None

    cur.execute(
        "SELECT id, name, COALESCE(current_balance, 0) AS current_balance, credit_limit "
        "FROM public.customers WHERE id = %s LIMIT 1 FOR UPDATE;",
        (cid,),
    )
    row = cur.fetchone()
    if not row or row.get("credit_limit") is None:
        return None

    limit_dec = to_dec(row["credit_limit"])
    curr_bal = to_dec(row["current_balance"])
    projected = to_dec(curr_bal + max(DEC_0, delta_dec))
    if projected > limit_dec:
        cname = clean_str(row.get("name")) or cid
        raise ValueError(
            f"تجاوز حد الائتمان المعتمد للعميل ({cname}): الرصيد المتوقع ({projected}) يتجاوز الحد الأقصى ({limit_dec})"
        )
    return {
        "customer_id": cid,
        "current_balance": curr_bal,
        "delta_credit": max(DEC_0, delta_dec),
        "projected_balance": projected,
        "credit_limit": limit_dec,
    }


def assert_order_credit_limit(cur, customer_id, total_amount, paid_amount, exchange_rate, existing_order=None):
    """Decimal-only wrapper enforcing customer credit limit during order creation or update."""
    rate_dec = to_dec(exchange_rate or 1, DEC_6)
    rate_dec = rate_dec if rate_dec > DEC_0 else Decimal("1.000000")
    new_rem = max(DEC_0, to_dec(to_dec(total_amount) - to_dec(paid_amount)))
    new_base = to_dec(new_rem * rate_dec)
    old_base = DEC_0
    if existing_order:
        o_rate = to_dec(existing_order.get("exchange_rate") or 1, DEC_6)
        o_rate = o_rate if o_rate > DEC_0 else Decimal("1.000000")
        o_rem = max(DEC_0, to_dec(to_dec(existing_order.get("total_amount")) - to_dec(existing_order.get("paid_amount"))))
        old_base = to_dec(o_rem * o_rate)
    return assert_customer_credit_limit(cur, customer_id, new_base, existing_credit_base=old_base)


def _parse_credit_limit(raw_val):
    if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
        return None
    try:
        dec = to_dec(Decimal(str(raw_val).strip()))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("قيمة حد الائتمان غير صالحة؛ يجب أن تكون رقماً غير سالب أو فارغة")
    if dec < DEC_0:
        raise ValueError("حد الائتمان لا يمكن أن يكون سالباً")
    return dec


def _parse_terms_days(raw_val):
    if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
        return None
    try:
        days = int(str(raw_val).strip())
    except (ValueError, TypeError):
        raise ValueError("مدة شروط السداد (payment_terms_days) يجب أن تكون عدداً صحيحاً غير سالب")
    if days < 0:
        raise ValueError("مدة شروط السداد لا يمكن أن تكون سالبة")
    return days


def update_party_credit_settings(party_type, party_id, payload, actor=None, cur=None):
    """Updates credit_limit and/or payment_terms_days for a customer or supplier with audit logging."""
    ptype = clean_str(party_type).lower()
    if ptype not in ("customer", "supplier"):
        raise ValueError("نوع الطرف غير صالح؛ يجب أن يكون customer أو supplier")
    pid = clean_str(party_id)
    if not pid:
        raise ValueError("معرف العميل أو المورد مطلوب")

    data = (payload or {}).get("data") or (payload or {})
    has_limit = "credit_limit" in data
    has_terms = "payment_terms_days" in data
    if not has_limit and not has_terms:
        raise ValueError("يجب تمرير credit_limit أو payment_terms_days للتحديث")

    new_limit = _parse_credit_limit(data.get("credit_limit")) if has_limit else None
    new_terms = _parse_terms_days(data.get("payment_terms_days")) if has_terms else None
    table_name = "customers" if ptype == "customer" else "suppliers"

    def _run(c):
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))
        c.execute(_SELECT_PARTY_SQL[ptype], (pid,))
        old_row = c.fetchone()
        if not old_row:
            raise ValueError(f"السجل ({pid}) غير موجود في جدول {table_name}")

        final_limit = new_limit if has_limit else old_row.get("credit_limit")
        final_terms = new_terms if has_terms else int(old_row.get("payment_terms_days") or 0)
        c.execute(_UPDATE_PARTY_SQL[ptype], (final_limit, final_terms, pid))
        updated = dict(c.fetchone())
        log_audit_event(
            entity_type=table_name,
            entity_id=pid,
            action="UPDATE",
            old_values={
                "credit_limit": str(old_row["credit_limit"]) if old_row.get("credit_limit") is not None else None,
                "payment_terms_days": int(old_row.get("payment_terms_days") or 0),
            },
            new_values={
                "credit_limit": str(final_limit) if final_limit is not None else None,
                "payment_terms_days": final_terms,
            },
            user_id=uid,
            document_no=pid,
            details=f"تحديث حدود الائتمان وشروط السداد للطرف {updated.get('name') or pid}",
            cur=c,
        )
        return {
            "id": updated["id"],
            "party_type": ptype,
            "name": updated.get("name"),
            "current_balance": float(to_dec(updated.get("current_balance"))),
            "credit_limit": float(to_dec(final_limit)) if final_limit is not None else None,
            "payment_terms_days": final_terms,
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=True) as c:
        return _run(c)
