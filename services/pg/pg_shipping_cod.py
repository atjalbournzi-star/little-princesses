# services/pg/pg_shipping_cod.py
# Wave ECO1B: Shipping Carriers, Shipments & Carrier Account Resolution (<= 200L)

import re
from contextlib import nullcontext
from decimal import ROUND_HALF_UP, Decimal

from services.security.pii_crypto import encrypt_pii
from services.shipping.carrier_adapters import (
    build_waybill_stub,
    normalize_adapter_type,
)

from .coa_guards import assert_postable_account
from .db_pool import generate_id, get_db_cursor
from .decimal_math import resolve_base_currency

_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_Q2 = Decimal("0.01")


def _dec2(val, default: str = "0") -> Decimal:
    raw = default if val in (None, "") else str(val).strip()
    return Decimal(raw).quantize(_Q2, rounding=ROUND_HALF_UP)


def _ensure_system_account(cur, code: str, name_ar: str, name_en: str, acc_type: str, category: str, parent_id: str, parent_code: str, normal_bal: str) -> str:
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE account_code = %s AND is_postable = TRUE LIMIT 1;", (code,))
    row = cur.fetchone()
    if row:
        return row["id"]
    base_curr = resolve_base_currency(cur)
    new_id = generate_id(f"ACC{code}")
    cur.execute(
        "INSERT INTO public.chart_of_accounts ("
        "id, account_code, account_name, account_name_en, account_type, account_category, "
        "parent_account_id, parent_account_code, level, is_group, is_postable, normal_balance, currency"
        ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,2,FALSE,TRUE,%s,%s) ON CONFLICT (tenant_id, account_code) DO NOTHING;",
        (new_id, code, name_ar, name_en, acc_type, category, parent_id, parent_code, normal_bal, base_curr),
    )
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE account_code = %s LIMIT 1;", (code,))
    return cur.fetchone()["id"]


def resolve_carrier_accounts(cur, carrier: dict, currency: str) -> dict:
    ar_acc = assert_postable_account(cur, "104", currency)
    cod_raw = carrier.get("cod_clearing_account_id")
    cod_acc = assert_postable_account(cur, cod_raw, currency) if cod_raw else _ensure_system_account(
        cur, "109", "ذمم شركات الشحن (تحصيل COD)", "Carrier COD Clearing", "أصول", "Receivables", "ACC-1", "1", "Debit"
    )
    exp_raw = carrier.get("shipping_expense_account_id")
    exp_acc = assert_postable_account(cur, exp_raw, currency) if exp_raw else _ensure_system_account(
        cur, "509", "مصاريف الشحن والتوصيل والمرتجع", "Shipping & RTO Expense", "مصروفات", "Expenses", "ACC-5", "5", "Debit"
    )
    return {"ar": ar_acc, "cod_clearing": cod_acc, "shipping_expense": exp_acc}


def upsert_shipping_carrier(tenant_id: str, payload: dict, *, cur=None) -> dict:
    code = str(payload.get("code") or "").strip().lower()
    if not _CODE_RE.match(code):
        raise ValueError("Invalid carrier code.")
    adapter = normalize_adapter_type(payload.get("adapter_type") or "local")
    fee = _dec2(payload.get("default_fee"), "0")
    raw_secret = str(payload.get("webhook_secret") or "").strip()
    sec_enc = encrypt_pii(raw_secret, aad=f"carrier:{tenant_id}:{code}") if raw_secret else None
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        c.execute(
            "INSERT INTO public.shipping_carriers ("
            "tenant_id, code, name_ar, adapter_type, webhook_secret_enc, cod_clearing_account_id, "
            "shipping_expense_account_id, default_fee, currency, is_active"
            ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (tenant_id, code) DO UPDATE SET "
            "name_ar=EXCLUDED.name_ar, adapter_type=EXCLUDED.adapter_type, "
            "webhook_secret_enc=COALESCE(EXCLUDED.webhook_secret_enc, shipping_carriers.webhook_secret_enc), "
            "cod_clearing_account_id=EXCLUDED.cod_clearing_account_id, "
            "shipping_expense_account_id=EXCLUDED.shipping_expense_account_id, "
            "default_fee=EXCLUDED.default_fee, currency=EXCLUDED.currency, is_active=EXCLUDED.is_active, "
            "updated_at=CURRENT_TIMESTAMP RETURNING id, code, name_ar, adapter_type, default_fee, currency, is_active;",
            (
                tenant_id, code, str(payload.get("name_ar") or code).strip(), adapter, sec_enc,
                payload.get("cod_clearing_account_id"), payload.get("shipping_expense_account_id"),
                fee, str(payload.get("currency") or "SAR").strip().upper(), bool(payload.get("is_active", True)),
            ),
        )
        row = dict(c.fetchone())
        row["default_fee"] = str(row["default_fee"])
        return row


def create_shipment(tenant_id: str, payload: dict, *, actor: str | None = None, cur=None) -> dict:
    order_id = str(payload.get("order_id") or "").strip()
    carrier_id = int(payload.get("carrier_id") or 0)
    if not order_id or carrier_id <= 0:
        raise ValueError("order_id and carrier_id are required.")
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        c.execute("SELECT * FROM public.shipping_carriers WHERE tenant_id=%s AND id=%s;", (tenant_id, carrier_id))
        car = c.fetchone()
        if not car:
            raise ValueError(f"Shipping carrier {carrier_id} not found.")
        wb = build_waybill_stub(car["adapter_type"], order_id, payload.get("tracking_no"))
        cod_amt = _dec2(payload.get("cod_amount"), "0")
        ship_fee = _dec2(payload.get("shipping_fee"), str(car["default_fee"]))
        rto_fee = _dec2(payload.get("rto_fee"), str(ship_fee))
        c.execute(
            "INSERT INTO public.shipments ("
            "tenant_id, order_id, carrier_id, tracking_no, waybill_url, status, garment_type, "
            "is_cod, cod_amount, shipping_fee, rto_fee, currency, updated_by"
            ") VALUES (%s,%s,%s,%s,%s,'CREATED',%s,%s,%s,%s,%s,%s,%s) RETURNING *;",
            (
                tenant_id, order_id, carrier_id, wb["tracking_no"], payload.get("waybill_url") or wb["waybill_url"],
                str(payload.get("garment_type") or "ready").strip().lower(), bool(payload.get("is_cod", True)),
                cod_amt, ship_fee, rto_fee, str(payload.get("currency") or car["currency"]).strip().upper(), actor,
            ),
        )
        row = dict(c.fetchone())
        for k in ("cod_amount", "shipping_fee", "rto_fee"):
            row[k] = str(row[k])
        return row
