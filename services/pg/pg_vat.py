# services/pg/pg_vat.py
# Multi-Rate VAT Engine (STANDARD 15%, EXEMPT 0%, ZERO_RATED 0%) & VAT Return Trial-Balance Reconciliation

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec, allocate_exact
from .account_resolver import resolve_leaf_account
from .pg_financial_reports import get_trial_balance_pg

STANDARD_VAT_RATE = Decimal("0.1500")
_CAT_ALIASES = {
    "STANDARD": "STANDARD", "TAXABLE": "STANDARD", "VAT": "STANDARD", "S": "STANDARD", "15": "STANDARD", "15%": "STANDARD", "خاضع": "STANDARD",
    "EXEMPT": "EXEMPT", "E": "EXEMPT", "معفى": "EXEMPT", "معفي": "EXEMPT",
    "ZERO_RATED": "ZERO_RATED", "ZERO": "ZERO_RATED", "Z": "ZERO_RATED", "صفري": "ZERO_RATED", "صفرية": "ZERO_RATED",
}


def normalize_vat_spec(raw_cat=None, raw_rate=None):
    """Resolves authoritative (tax_category, tax_rate) for STANDARD (15%), EXEMPT (0%), ZERO_RATED (0%)."""
    cat_key = clean_str(raw_cat).upper().replace("-", "_").replace(" ", "_") if raw_cat not in (None, "") else ""
    if cat_key:
        cat = _CAT_ALIASES.get(cat_key)
        if not cat:
            raise ValueError(f"فئة ضريبة القيمة المضافة غير صالحة: {raw_cat} (المقبول: STANDARD, EXEMPT, ZERO_RATED)")
        if cat == "STANDARD":
            if raw_rate not in (None, ""):
                r = to_dec(raw_rate)
                r = to_dec(r / Decimal("100")) if r > Decimal("1.0000") else r
                if r <= DEC_0 or r > Decimal("1.0000"):
                    raise ValueError(f"نسبة الضريبة القياسية غير صالحة: {raw_rate}")
                return "STANDARD", r
            return "STANDARD", STANDARD_VAT_RATE
        return cat, DEC_0
    if raw_rate not in (None, ""):
        r = to_dec(raw_rate)
        r = to_dec(r / Decimal("100")) if r > Decimal("1.0000") else r
        if r < DEC_0 or r > Decimal("1.0000"):
            raise ValueError(f"نسبة الضريبة غير صالحة: {raw_rate}")
        return ("STANDARD", r) if r > DEC_0 else ("EXEMPT", DEC_0)
    return "EXEMPT", DEC_0


def apply_vat_to_lines(items, invoice_discount=DEC_0, price_key="total_price", out_prefix=""):
    """Applies proportional invoice discount and computes line-level VAT across STANDARD/EXEMPT/ZERO_RATED items."""
    if not items:
        return DEC_0
    disc = max(DEC_0, to_dec(invoice_discount))
    weights = [max(DEC_0, to_dec(it.get(price_key) or 0)) for it in items]
    disc_shares = allocate_exact(disc, weights) if (disc > DEC_0 and sum(weights, DEC_0) > DEC_0) else [DEC_0] * len(items)
    total_vat = DEC_0
    for idx, it in enumerate(items):
        cat, rate = normalize_vat_spec(it.get("tax_category") or it.get("vat_category"), it.get("tax_rate") or it.get("vat_rate"))
        taxable_base = max(DEC_0, to_dec(weights[idx] - disc_shares[idx]))
        vat_amt = to_dec(taxable_base * rate) if rate > DEC_0 else DEC_0
        it[f"{out_prefix}tax_category"] = cat
        it[f"{out_prefix}tax_rate"] = rate
        it[f"{out_prefix}tax_amount"] = vat_amt
        total_vat = to_dec(total_vat + vat_amt)
    return total_vat


def resolve_input_vat_account(cur, base_curr="YER"):
    cur.execute(
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (account_category = 'Input_VAT' OR account_code = '109') "
        "ORDER BY CASE WHEN account_category = 'Input_VAT' THEN 0 ELSE 1 END LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("حساب ضريبة المدخلات (109) غير موجود في شجرة الحسابات؛ طبّق Migration 017.")
    return resolve_leaf_account(cur, row["id"], base_curr)


def resolve_output_vat_account(cur, base_curr="YER"):
    cur.execute(
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (account_category = 'Output_VAT' OR account_code = '204') "
        "ORDER BY CASE WHEN account_category = 'Output_VAT' THEN 0 ELSE 1 END LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("حساب ضريبة المخرجات (204) غير موجود في شجرة الحسابات؛ طبّق Migration 017.")
    return resolve_leaf_account(cur, row["id"], base_curr)


def build_pos_return_debit_lines(cur, order_no, rev_acc, tot_amt, tax_amt, base_tot, rate, base_curr):
    """Builds balanced debit side for POS return separating Sales Revenue (401) and Output VAT (204)."""
    t_amt = min(to_dec(tot_amt), max(DEC_0, to_dec(tax_amt)))
    net_rev = to_dec(to_dec(tot_amt) - t_amt)
    base_tax = to_dec(t_amt * to_dec(rate)) if t_amt > DEC_0 else DEC_0
    base_rev = to_dec(to_dec(base_tot) - base_tax)
    lines = []
    if net_rev > DEC_0:
        lines.append((rev_acc, f"مدين - عكس إيراد/مرتجع مبيعات {order_no}", net_rev, DEC_0, base_rev, DEC_0))
    if t_amt > DEC_0:
        vat_acc = resolve_output_vat_account(cur, base_curr)
        lines.append((vat_acc, f"مدين - عكس ضريبة مخرجات مرتجع {order_no}", t_amt, DEC_0, base_tax, DEC_0))
    return lines


def get_vat_return_report_pg(params=None):
    """Generates VAT Return Report (STANDARD/EXEMPT/ZERO_RATED) and reconciles Net VAT with Trial Balance."""
    p = params or {}
    start_date = clean_str(p.get("start_date")) or "2026-01-01"
    end_date = clean_str(p.get("end_date")) or "2026-12-31"
    sales_boxes = {k: {"taxable_base": DEC_0, "vat_amount": DEC_0} for k in ("STANDARD", "ZERO_RATED", "EXEMPT")}
    pur_boxes = {k: {"taxable_base": DEC_0, "vat_amount": DEC_0} for k in ("STANDARD", "ZERO_RATED", "EXEMPT")}

    with get_db_cursor(commit=False) as cur:
        cur.execute(
            """
            SELECT oi.tax_category,
                   COALESCE(SUM(oi.total_price * COALESCE(o.exchange_rate, 1)), 0) AS base_amt,
                   COALESCE(SUM(oi.tax_amount * COALESCE(o.exchange_rate, 1)), 0) AS vat_amt
            FROM public.order_items oi
            JOIN public.orders o ON oi.order_id = o.id
            WHERE o.order_date BETWEEN %s AND %s
              AND LOWER(COALESCE(o.status, '')) NOT IN ('cancelled', 'draft')
            GROUP BY oi.tax_category;
            """,
            (start_date, end_date),
        )
        for r in cur.fetchall():
            cat = r["tax_category"] if r["tax_category"] in sales_boxes else "EXEMPT"
            sales_boxes[cat]["taxable_base"] = to_dec(sales_boxes[cat]["taxable_base"] + to_dec(r["base_amt"]))
            sales_boxes[cat]["vat_amount"] = to_dec(sales_boxes[cat]["vat_amount"] + to_dec(r["vat_amt"]))

        cur.execute(
            """
            SELECT oi.tax_category,
                   COALESCE(SUM(oi.total_price * COALESCE(o.exchange_rate, 1)), 0) AS ret_base,
                   COALESCE(SUM(oi.tax_amount * COALESCE(o.exchange_rate, 1)), 0) AS ret_vat
            FROM public.order_items oi
            JOIN public.orders o ON oi.order_id = o.id
            JOIN public.journal_entries j ON j.ref_id = o.id AND j.ref_type = 'POSReturn' AND j.status = 'Posted'
            WHERE j.entry_date BETWEEN %s AND %s
            GROUP BY oi.tax_category;
            """,
            (start_date, end_date),
        )
        sales_ret_vat = DEC_0
        for r in cur.fetchall():
            cat = r["tax_category"] if r["tax_category"] in sales_boxes else "EXEMPT"
            sales_boxes[cat]["taxable_base"] = to_dec(sales_boxes[cat]["taxable_base"] - to_dec(r["ret_base"]))
            sales_boxes[cat]["vat_amount"] = to_dec(sales_boxes[cat]["vat_amount"] - to_dec(r["ret_vat"]))
            sales_ret_vat = to_dec(sales_ret_vat + to_dec(r["ret_vat"]))

        cur.execute(
            """
            SELECT pi.tax_category,
                   COALESCE(SUM(pi.total_price * COALESCE(p.exchange_rate, 1)), 0) AS base_amt,
                   COALESCE(SUM(pi.tax_amount * COALESCE(p.exchange_rate, 1)), 0) AS vat_amt
            FROM public.purchase_items pi
            JOIN public.purchases p ON pi.purchase_id = p.id
            WHERE p.invoice_date BETWEEN %s AND %s
              AND LOWER(COALESCE(p.receipt_status, '')) NOT IN ('cancelled')
            GROUP BY pi.tax_category;
            """,
            (start_date, end_date),
        )
        for r in cur.fetchall():
            cat = r["tax_category"] if r["tax_category"] in pur_boxes else "EXEMPT"
            pur_boxes[cat]["taxable_base"] = to_dec(pur_boxes[cat]["taxable_base"] + to_dec(r["base_amt"]))
            pur_boxes[cat]["vat_amount"] = to_dec(pur_boxes[cat]["vat_amount"] + to_dec(r["vat_amt"]))

    out_vat = sum((b["vat_amount"] for b in sales_boxes.values()), DEC_0)
    in_vat = sum((b["vat_amount"] for b in pur_boxes.values()), DEC_0)
    net_vat = to_dec(out_vat - in_vat)

    tb = get_trial_balance_pg({"start_date": start_date, "end_date": end_date})
    tb_rows = tb.get("rows") or tb.get("accounts") or []
    tb_out_vat, tb_in_vat = DEC_0, DEC_0
    for r in tb_rows:
        code = clean_str(r.get("code") or r.get("account_code"))
        dr = to_dec(r.get("total_debit_base") if r.get("total_debit_base") is not None else (r.get("total_debit") or r.get("debit") or 0))
        cr = to_dec(r.get("total_credit_base") if r.get("total_credit_base") is not None else (r.get("total_credit") or r.get("credit") or 0))
        if code == "204":
            tb_out_vat = to_dec(cr - dr)
        elif code == "109":
            tb_in_vat = to_dec(dr - cr)
    tb_net_vat = to_dec(tb_out_vat - tb_in_vat)
    recon_diff = abs(to_dec(net_vat - tb_net_vat))

    return {
        "success": True, "period": {"start_date": start_date, "end_date": end_date},
        "sales": {k: {"taxable_base": float(v["taxable_base"]), "vat_amount": float(v["vat_amount"])} for k, v in sales_boxes.items()},
        "purchases": {k: {"taxable_base": float(v["taxable_base"]), "vat_amount": float(v["vat_amount"])} for k, v in pur_boxes.items()},
        "sales_returns_vat": float(sales_ret_vat),
        "output_vat": float(out_vat), "input_vat": float(in_vat), "net_vat_payable": float(net_vat),
        "trial_balance_output_vat": float(tb_out_vat), "trial_balance_input_vat": float(tb_in_vat),
        "trial_balance_net_vat": float(tb_net_vat), "reconciliation_diff": float(recon_diff),
        "is_reconciled": (recon_diff == DEC_0 and out_vat == tb_out_vat and in_vat == tb_in_vat),
    }