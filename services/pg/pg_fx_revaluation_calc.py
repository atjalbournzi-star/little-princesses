# services/pg/pg_fx_revaluation_calc.py
# IAS 21 Read-Only Monetary Valuation Calculator (Foreign Cash/Banks, Open AR & Open AP)
# Architectural Standards: Strictly <= 220 lines, Decimal-only (Zero Float)

from datetime import date, timedelta
from decimal import Decimal
from .db_pool import clean_str
from .decimal_math import DEC_0, DEC_4, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_receivables_account, resolve_payables_account
from services.security.period_lock import normalize_date

_EXCLUDED_REFS = ("FX_REVALUATION", "FX_REVALUATION_REVERSAL")


def next_period_first_day(reval_date: date) -> str:
    """Returns YYYY-MM-DD for the 1st day of the month immediately following reval_date."""
    return (reval_date.replace(day=28) + timedelta(days=4)).replace(day=1).strftime("%Y-%m-%d")


def _build_item(category: str, side: str, account_id: str, curr: str, open_orig: Decimal, book_base: Decimal, c_rate: Decimal, extra: dict) -> dict | None:
    reval_base = to_dec(open_orig * c_rate)
    diff = to_dec(reval_base - book_base)
    pnl = diff if side == "ASSET" else to_dec(book_base - reval_base)
    if pnl == DEC_0:
        return None
    return {
        "category": category, "side": side, "account_id": account_id, "currency": curr,
        "open_orig": open_orig, "closing_rate": c_rate, "book_base": book_base,
        "revalued_base": reval_base, "diff_base": diff,
        "gain_base": pnl if pnl > DEC_0 else DEC_0,
        "loss_base": abs(pnl) if pnl < DEC_0 else DEC_0,
        **extra,
    }


def resolve_unrealized_fx_accounts(cur) -> tuple[str, str]:
    """Resolves Unrealized FX Gain (402.2 -> 402) and Loss (506.2 -> 506) postable accounts."""
    cur.execute("""
        SELECT id, account_code, account_category FROM public.chart_of_accounts
        WHERE is_active = TRUE AND is_postable = TRUE
          AND (account_category IN ('Exchange_Gain_Unrealized', 'Exchange_Loss_Unrealized', 'Exchange_Gain', 'Exchange_Loss')
               OR account_code IN ('402.2', '402', '506.2', '506')
               OR id IN ('ACC-402-2', 'ACC-402', 'ACC-506-2', 'ACC-506'))
        ORDER BY account_code ASC;
    """)
    rows = cur.fetchall() or []
    gain = next((r["id"] for r in rows if r["account_category"] == "Exchange_Gain_Unrealized" or r["account_code"] == "402.2"), None)
    gain = gain or next((r["id"] for r in rows if r["account_category"] == "Exchange_Gain" or r["account_code"] == "402"), "ACC-402")
    loss = next((r["id"] for r in rows if r["account_category"] == "Exchange_Loss_Unrealized" or r["account_code"] == "506.2"), None)
    loss = loss or next((r["id"] for r in rows if r["account_category"] == "Exchange_Loss" or r["account_code"] == "506"), "ACC-506")
    return gain, loss


def load_closing_rates(cur, base_curr: str, override_rates: dict | None = None) -> dict[str, Decimal]:
    """Loads active foreign currency closing rates from public.currencies with optional Decimal overrides."""
    cur.execute(
        "SELECT UPPER(code) AS code, exchange_rate FROM public.currencies "
        "WHERE is_active = TRUE AND UPPER(code) <> %s ORDER BY code ASC;",
        (base_curr,),
    )
    rates = {r["code"]: to_dec(r["exchange_rate"], DEC_6) for r in (cur.fetchall() or [])}
    for k, v in (override_rates or {}).items():
        code = clean_str(k).upper()
        if code and code != base_curr:
            val = to_dec(v, DEC_6)
            if val <= DEC_0:
                raise ValueError(f"سعر الإغلاق للعملة ({code}) يجب أن يكون أكبر من الصفر")
            rates[code] = val
    for code, rate in rates.items():
        if rate <= DEC_0:
            raise ValueError(f"سعر الصرف المسجل للعملة ({code}) غير صالح")
    return rates


def _calc_foreign_cash_items(cur, reval_date_str: str, base_curr: str, rates: dict[str, Decimal]) -> list[dict]:
    cur.execute("""
        SELECT a.id, a.account_code, a.account_name, UPPER(a.currency) AS curr,
               COALESCE(SUM(CASE WHEN UPPER(COALESCE(j.currency, %s)) = UPPER(a.currency)
                                      AND COALESCE(j.ref_type, '') <> ALL(%s)
                                 THEN l.debit - l.credit ELSE 0 END), 0) AS orig_net,
               COALESCE(SUM(l.debit_base - l.credit_base), 0) AS book_base
        FROM public.chart_of_accounts a
        LEFT JOIN public.journal_entry_lines l ON l.account_id = a.id
        LEFT JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
          AND j.status IN ('Posted', 'Reversed') AND j.entry_date::date <= %s::date
        WHERE (a.is_group = FALSE OR a.is_group IS NULL) AND a.is_postable = TRUE AND a.is_active = TRUE
          AND UPPER(COALESCE(a.currency, %s)) <> %s
        GROUP BY a.id, a.account_code, a.account_name, a.currency ORDER BY a.id ASC;
    """, (base_curr, list(_EXCLUDED_REFS), reval_date_str, base_curr, base_curr))
    items = []
    for r in (cur.fetchall() or []):
        orig_bal, c_rate = to_dec(r["orig_net"]), rates.get(r["curr"])
        if orig_bal == DEC_0 or not c_rate:
            continue
        it = _build_item("CASH_BANK", "ASSET", r["id"], r["curr"], orig_bal, to_dec(r["book_base"]), c_rate, {"account_code": r["account_code"], "account_name": r["account_name"]})
        if it:
            items.append(it)
    return items


def _calc_open_ar_items(cur, reval_date_str: str, base_curr: str, rates: dict[str, Decimal]) -> list[dict]:
    ar_acc = resolve_receivables_account(cur)
    cur.execute("""
        SELECT o.id, o.order_no, UPPER(o.currency) AS curr, o.exchange_rate,
               COALESCE(o.total_amount, 0) AS total_amount, COALESCE(o.paid_amount, 0) AS paid_amount,
               COALESCE((SELECT SUM(CASE WHEN UPPER(COALESCE(p.currency, %s)) = UPPER(o.currency) THEN p.amount
                                         ELSE CASE WHEN o.exchange_rate > 0 THEN p.base_amount / o.exchange_rate ELSE 0 END END)
                         FROM public.payments p WHERE p.order_id = o.id AND p.payment_type = 'Receipt'
                           AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')
                           AND p.date::date <= %s::date), 0) AS paid_as_of
        FROM public.orders o
        WHERE UPPER(COALESCE(o.currency, %s)) <> %s AND o.order_date::date <= %s::date
          AND LOWER(COALESCE(o.status, '')) NOT IN ('cancelled', 'canceled', 'returned', 'draft', 'void')
        ORDER BY o.id ASC;
    """, (base_curr, reval_date_str, base_curr, base_curr, reval_date_str))
    items = []
    for r in (cur.fetchall() or []):
        open_orig = max(DEC_0, to_dec(to_dec(r["total_amount"]) - max(to_dec(r["paid_as_of"]), to_dec(r["paid_amount"]))))
        c_rate, hist_rate = rates.get(r["curr"]), to_dec(r["exchange_rate"] or 1, DEC_6)
        if open_orig <= DEC_4 or not c_rate or hist_rate <= DEC_0:
            continue
        it = _build_item("AR", "ASSET", ar_acc, r["curr"], open_orig, to_dec(open_orig * hist_rate), c_rate, {"document_id": r["id"], "document_no": r["order_no"], "historical_rate": hist_rate})
        if it:
            items.append(it)
    return items


def _calc_open_ap_items(cur, reval_date_str: str, base_curr: str, rates: dict[str, Decimal]) -> list[dict]:
    ap_acc = resolve_payables_account(cur)
    cur.execute("""
        SELECT p.id, p.invoice_no, UPPER(p.currency) AS curr, p.exchange_rate,
               COALESCE(p.original_amount, 0) + COALESCE(p.shipping_cost, 0) + COALESCE(p.transfer_fee, 0)
               + COALESCE(p.tax_amount, 0) - COALESCE(p.discount, 0) AS net_orig,
               COALESCE((SELECT SUM(ABS(it.total_cost)) FROM public.inventory_transactions it
                         WHERE it.reference_id = p.id AND it.transaction_type = 'PURCHASE_RETURN'), 0) AS ret_yer,
               COALESCE((SELECT SUM(CASE WHEN UPPER(COALESCE(py.currency, %s)) = UPPER(p.currency) THEN py.amount
                                         ELSE CASE WHEN p.exchange_rate > 0 THEN py.base_amount / p.exchange_rate ELSE 0 END END)
                         FROM public.payments py WHERE py.invoice_id = p.id AND py.payment_type = 'Payment'
                           AND LOWER(COALESCE(py.status, '')) NOT IN ('cancelled', 'reversed')
                           AND py.date::date <= %s::date), 0) AS paid_orig
        FROM public.purchases p
        WHERE UPPER(COALESCE(p.currency, %s)) <> %s AND p.invoice_date::date <= %s::date
          AND LOWER(COALESCE(p.receipt_status, '')) NOT IN ('cancelled', 'canceled', 'ملغاة', 'ملغي')
          AND LOWER(COALESCE(p.payment_status, '')) NOT IN ('paid', 'مدفوعة', 'مسددة')
        ORDER BY p.id ASC;
    """, (base_curr, reval_date_str, base_curr, base_curr, reval_date_str))
    items = []
    for r in (cur.fetchall() or []):
        c_rate, hist_rate = rates.get(r["curr"]), to_dec(r["exchange_rate"] or 1, DEC_6)
        if not c_rate or hist_rate <= DEC_0:
            continue
        open_orig = max(DEC_0, to_dec(to_dec(r["net_orig"]) - to_dec(to_dec(r["ret_yer"]) / hist_rate) - to_dec(r["paid_orig"])))
        if open_orig <= DEC_4:
            continue
        it = _build_item("AP", "LIABILITY", ap_acc, r["curr"], open_orig, to_dec(open_orig * hist_rate), c_rate, {"document_id": r["id"], "document_no": r["invoice_no"], "historical_rate": hist_rate})
        if it:
            items.append(it)
    return items


def compute_fx_revaluation_preview(cur, payload: dict | None = None) -> dict:
    """Computes read-only IAS 21 unrealized FX valuation across Cash/Bank, AR, and AP."""
    data = (payload or {}).get("data") or (payload or {})
    d_obj, reval_date_str, default_period = normalize_date(data.get("revaluation_date") or data.get("date"))
    period_key = clean_str(data.get("period_key") or default_period)
    rev_date_str = clean_str(data.get("reversal_date")) or next_period_first_day(d_obj)
    base_curr = resolve_base_currency(cur)
    rates = load_closing_rates(cur, base_curr, data.get("closing_rates"))
    gain_acc, loss_acc = resolve_unrealized_fx_accounts(cur)
    items = (
        _calc_foreign_cash_items(cur, reval_date_str, base_curr, rates)
        + _calc_open_ar_items(cur, reval_date_str, base_curr, rates)
        + _calc_open_ap_items(cur, reval_date_str, base_curr, rates)
    )
    total_gain = sum((it["gain_base"] for it in items), DEC_0)
    total_loss = sum((it["loss_base"] for it in items), DEC_0)
    return {
        "revaluation_date": reval_date_str, "reversal_date": rev_date_str,
        "period_key": period_key, "base_currency": base_curr,
        "closing_rates": {k: str(v) for k, v in rates.items()},
        "gain_account_id": gain_acc, "loss_account_id": loss_acc,
        "items": items, "items_count": len(items),
        "total_gain_base": to_dec(total_gain), "total_loss_base": to_dec(total_loss),
        "net_pnl_base": to_dec(total_gain - total_loss),
    }
