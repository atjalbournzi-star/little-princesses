# services/pg/pg_ksa_pricing.py
# Wave ECO1A: Cross-Border KSA/Yemen Price Lists, Customs/Shipping/VAT Decimal Engine & Catalog Export (<= 220L)

import re
from contextlib import nullcontext
from decimal import ROUND_HALF_UP, Decimal

from .db_pool import get_db_cursor

QUANT2 = Decimal("0.01")
QUANT4 = Decimal("0.0001")
QUANT6 = Decimal("0.000001")
REGIME_VAT_MAP = {
    "SA_LOCAL_15": Decimal("0.1500"),
    "EXPORT_0": Decimal("0.0000"),
    "YE_EXEMPT_0": Decimal("0.0000"),
}
_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")


def to_decimal(val, default: str = "0") -> Decimal:
    if val is None or val == "":
        return Decimal(default)
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val).strip())


def round_money(val: Decimal) -> Decimal:
    return val.quantize(QUANT2, rounding=ROUND_HALF_UP)


def compute_ksa_item_pricing(
    *,
    base_cost_amount,
    fx_rate_from_base=Decimal(1),
    list_price_net=None,
    margin_pct=None,
    shipping_addon=Decimal(0),
    customs_pct=Decimal(0),
    customs_duty=None,
    tax_regime: str = "SA_LOCAL_15",
    vat_rate=None,
) -> dict:
    """Computes exact Decimal net, shipping, customs, VAT (SA_LOCAL_15 vs EXPORT_0) and gross price."""
    regime = str(tax_regime or "SA_LOCAL_15").strip().upper()
    if regime not in REGIME_VAT_MAP:
        raise ValueError(f"Unsupported tax_regime: {regime}")
    cost_d = to_decimal(base_cost_amount)
    fx_d = to_decimal(fx_rate_from_base, "1")
    if cost_d < 0 or fx_d <= 0:
        raise ValueError("base_cost_amount must be >= 0 and fx_rate_from_base > 0.")

    if list_price_net is not None and str(list_price_net).strip() != "":
        net_d = round_money(to_decimal(list_price_net))
    else:
        net_d = round_money(cost_d * fx_d * (Decimal(1) + to_decimal(margin_pct, "0")))

    ship_d = round_money(to_decimal(shipping_addon))
    cust_d = round_money(to_decimal(customs_duty)) if customs_duty is not None else round_money(net_d * to_decimal(customs_pct))
    eff_vat = REGIME_VAT_MAP[regime] if vat_rate is None else to_decimal(vat_rate)
    if regime in ("EXPORT_0", "YE_EXEMPT_0"):
        eff_vat = Decimal("0.0000")

    taxable = net_d + ship_d + cust_d
    vat_amt = round_money(taxable * eff_vat)
    return {
        "base_cost_amount": round_money(cost_d),
        "list_price_net": net_d,
        "shipping_addon": ship_d,
        "customs_duty": cust_d,
        "taxable_base": taxable,
        "tax_regime": regime,
        "vat_rate": eff_vat.quantize(QUANT4, rounding=ROUND_HALF_UP),
        "vat_amount": vat_amt,
        "final_price_gross": round_money(taxable + vat_amt),
    }


def _fmt_price_list(row: dict) -> dict:
    return {
        "id": row["id"], "code": row["code"], "name_ar": row["name_ar"],
        "market_code": row["market_code"], "currency": row["currency"],
        "tax_regime": row["tax_regime"], "vat_rate": str(row["vat_rate"]),
        "fx_rate_from_base": str(row["fx_rate_from_base"]),
        "default_shipping_fee": str(row["default_shipping_fee"]),
        "default_customs_pct": str(row["default_customs_pct"]),
        "is_active": bool(row["is_active"]),
    }


def _fmt_price_item(row: dict) -> dict:
    return {
        "id": row["id"], "price_list_id": row["price_list_id"], "sku": row["sku"],
        "product_name_ar": row["product_name_ar"], "age_group": row["age_group"],
        "garment_type": row["garment_type"], "base_cost_amount": str(row["base_cost_amount"]),
        "list_price_net": str(row["list_price_net"]), "shipping_addon": str(row["shipping_addon"]),
        "customs_duty": str(row["customs_duty"]), "vat_amount": str(row["vat_amount"]),
        "final_price_gross": str(row["final_price_gross"]), "is_active": bool(row["is_active"]),
    }


def _with_pricing_cur(tenant_id: str, fn, *, commit: bool = False, cur=None):
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=commit, tenant_id=tenant_id)) as active_cur:
        return fn(active_cur)


def upsert_price_list(tenant_id: str, payload: dict, *, actor: str | None = None, cur=None) -> dict:
    code = str(payload.get("code") or "").strip().lower()
    if not _CODE_RE.match(code):
        raise ValueError("Invalid price list code (lowercase alphanumeric, -, _).")
    regime = str(payload.get("tax_regime") or "SA_LOCAL_15").strip().upper()
    if regime not in REGIME_VAT_MAP:
        raise ValueError(f"Unsupported tax_regime: {regime}")
    vat_d = REGIME_VAT_MAP[regime] if payload.get("vat_rate") is None else to_decimal(payload.get("vat_rate"))
    if regime in ("EXPORT_0", "YE_EXEMPT_0"):
        vat_d = Decimal("0.0000")
    fx_d = to_decimal(payload.get("fx_rate_from_base"), "1").quantize(QUANT6, rounding=ROUND_HALF_UP)
    ship_d = round_money(to_decimal(payload.get("default_shipping_fee"), "0"))
    cust_d = to_decimal(payload.get("default_customs_pct"), "0").quantize(QUANT4, rounding=ROUND_HALF_UP)
    sql_q = (
        "INSERT INTO public.price_lists ("
        "tenant_id, code, name_ar, market_code, currency, tax_regime, vat_rate, "
        "fx_rate_from_base, default_shipping_fee, default_customs_pct, is_active, updated_by"
        ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (tenant_id, code) DO UPDATE SET "
        "name_ar=EXCLUDED.name_ar, market_code=EXCLUDED.market_code, currency=EXCLUDED.currency, "
        "tax_regime=EXCLUDED.tax_regime, vat_rate=EXCLUDED.vat_rate, "
        "fx_rate_from_base=EXCLUDED.fx_rate_from_base, default_shipping_fee=EXCLUDED.default_shipping_fee, "
        "default_customs_pct=EXCLUDED.default_customs_pct, is_active=EXCLUDED.is_active, "
        "updated_by=EXCLUDED.updated_by, updated_at=CURRENT_TIMESTAMP RETURNING *;"
    )
    params = (
        tenant_id, code, str(payload.get("name_ar") or code).strip(),
        str(payload.get("market_code") or "SA").strip().upper(),
        str(payload.get("currency") or "SAR").strip().upper(),
        regime, vat_d, fx_d, ship_d, cust_d, bool(payload.get("is_active", True)), actor,
    )
    return _with_pricing_cur(tenant_id, lambda c: (c.execute(sql_q, params), _fmt_price_list(dict(c.fetchone())))[1], commit=True, cur=cur)


def list_price_lists(tenant_id: str, market_code: str | None = None, cur=None) -> list:
    sql_q = "SELECT * FROM public.price_lists WHERE tenant_id = %s"
    params = [tenant_id]
    if market_code:
        sql_q += " AND market_code = %s"
        params.append(str(market_code).strip().upper())
    sql_q += " ORDER BY id DESC;"
    return _with_pricing_cur(tenant_id, lambda c: (c.execute(sql_q, tuple(params)), [_fmt_price_list(dict(r)) for r in c.fetchall()])[1], commit=False, cur=cur)


def upsert_price_list_item(tenant_id: str, price_list_id: int, payload: dict, cur=None) -> dict:
    def _exec(c):
        c.execute("SELECT * FROM public.price_lists WHERE tenant_id=%s AND id=%s;", (tenant_id, int(price_list_id)))
        pl = c.fetchone()
        if not pl:
            raise ValueError(f"Price list {price_list_id} not found for tenant.")
        calc = compute_ksa_item_pricing(
            base_cost_amount=payload.get("base_cost_amount", 0), fx_rate_from_base=pl["fx_rate_from_base"],
            list_price_net=payload.get("list_price_net"), margin_pct=payload.get("margin_pct"),
            shipping_addon=payload.get("shipping_addon", pl["default_shipping_fee"]),
            customs_pct=pl["default_customs_pct"], customs_duty=payload.get("customs_duty"),
            tax_regime=pl["tax_regime"], vat_rate=pl["vat_rate"],
        )
        sku = str(payload.get("sku") or "").strip()
        if not sku:
            raise ValueError("sku is required.")
        c.execute(
            "INSERT INTO public.price_list_items ("
            "tenant_id, price_list_id, sku, product_name_ar, age_group, garment_type, "
            "base_cost_amount, list_price_net, shipping_addon, customs_duty, vat_amount, final_price_gross, is_active"
            ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (tenant_id, price_list_id, sku, age_group) DO UPDATE SET "
            "product_name_ar=EXCLUDED.product_name_ar, garment_type=EXCLUDED.garment_type, "
            "base_cost_amount=EXCLUDED.base_cost_amount, list_price_net=EXCLUDED.list_price_net, "
            "shipping_addon=EXCLUDED.shipping_addon, customs_duty=EXCLUDED.customs_duty, "
            "vat_amount=EXCLUDED.vat_amount, final_price_gross=EXCLUDED.final_price_gross, "
            "is_active=EXCLUDED.is_active, updated_at=CURRENT_TIMESTAMP RETURNING *;",
            (
                tenant_id, int(price_list_id), sku, str(payload.get("product_name_ar") or sku).strip(),
                str(payload.get("age_group") or "2-13y").strip(),
                str(payload.get("garment_type") or "ready").strip().lower(),
                calc["base_cost_amount"], calc["list_price_net"], calc["shipping_addon"],
                calc["customs_duty"], calc["vat_amount"], calc["final_price_gross"],
                bool(payload.get("is_active", True)),
            ),
        )
        return _fmt_price_item(dict(c.fetchone()))

    return _with_pricing_cur(tenant_id, _exec, commit=True, cur=cur)


def export_ksa_catalog(tenant_id: str, price_list_code: str, cur=None) -> dict:
    def _exec(c):
        c.execute("SELECT * FROM public.price_lists WHERE tenant_id=%s AND code=%s;", (tenant_id, str(price_list_code).strip().lower()))
        pl = c.fetchone()
        if not pl:
            raise ValueError(f"Price list '{price_list_code}' not found.")
        c.execute(
            "SELECT * FROM public.price_list_items WHERE tenant_id=%s AND price_list_id=%s AND is_active=TRUE ORDER BY sku ASC, age_group ASC;",
            (tenant_id, pl["id"]),
        )
        items = [_fmt_price_item(dict(r)) for r in c.fetchall()]
        return {"price_list": _fmt_price_list(dict(pl)), "item_count": len(items), "items": items}

    return _with_pricing_cur(tenant_id, _exec, commit=False, cur=cur)
