# services/pg/pg_shipping_webhook.py
# Wave ECO1B: HMAC-Verified, Replay-Safe Carrier Webhook Processor & COD/RTO/CAPI Trigger (<= 220L)

import hashlib
from contextlib import nullcontext

from services.security.pii_crypto import decrypt_pii
from services.shipping.capi_outbox import enqueue_purchase_conversion
from services.shipping.carrier_adapters import (
    can_transition_status,
    normalize_carrier_status,
    verify_webhook_signature,
)

from .db_pool import get_db_cursor
from .pg_feature_flags import is_feature_enabled
from .pg_shipping_cod_accounting import (
    post_cod_delivery_clearing,
    post_rto_accounting_and_restock,
)


def process_carrier_webhook(
    tenant_id: str,
    carrier_code: str,
    raw_body: bytes,
    signature: str,
    payload: dict,
    *,
    bypass_flag: bool = False,
    actor: str = "carrier_webhook",
    cur=None,
) -> dict:
    """Validates Feature Flag + HMAC + Event Idempotency, updates shipment & triggers COD/RTO/CAPI."""
    code = str(carrier_code or "").strip().lower()
    evt_id = str(payload.get("event_id") or "").strip()
    trk = str(payload.get("tracking_no") or "").strip()
    if not code or not evt_id or not trk:
        raise ValueError("carrier_code, event_id, and tracking_no are required.")
    mapped_status = normalize_carrier_status(payload.get("status") or "")
    body_sha = hashlib.sha256(raw_body or b"").hexdigest()

    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        if not bypass_flag and not is_feature_enabled(tenant_id, "shipping.webhooks_enabled", default=False, cur=c):
            return {"applied": False, "reason": "FLAG_OFF"}

        c.execute("SELECT * FROM public.shipping_carriers WHERE tenant_id=%s AND code=%s AND is_active=TRUE;", (tenant_id, code))
        car = c.fetchone()
        if not car or not car.get("webhook_secret_enc"):
            raise PermissionError("Carrier webhook secret is not configured.")
        secret = decrypt_pii(car["webhook_secret_enc"], aad=f"carrier:{tenant_id}:{code}")
        if not verify_webhook_signature(secret, raw_body, signature):
            raise PermissionError("Invalid carrier HMAC webhook signature.")

        c.execute(
            "INSERT INTO public.shipping_webhook_events ("
            "tenant_id, carrier_id, event_id, tracking_no, mapped_status, payload_sha256"
            ") VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (tenant_id, carrier_id, event_id) DO NOTHING RETURNING id;",
            (tenant_id, car["id"], evt_id, trk, mapped_status, body_sha),
        )
        if not c.fetchone():
            return {"applied": False, "duplicate": True, "event_id": evt_id}

        c.execute(
            "SELECT * FROM public.shipments WHERE tenant_id=%s AND carrier_id=%s AND tracking_no=%s FOR UPDATE;",
            (tenant_id, car["id"], trk),
        )
        shp = c.fetchone()
        if not shp:
            raise ValueError(f"Shipment not found for tracking_no={trk}.")
        shp_d = dict(shp)
        if not can_transition_status(shp_d["status"], mapped_status):
            raise ValueError(f"Invalid shipment transition {shp_d['status']} -> {mapped_status}.")

        c.execute(
            "UPDATE public.shipments SET status=%s, updated_by=%s, updated_at=CURRENT_TIMESTAMP WHERE tenant_id=%s AND id=%s;",
            (mapped_status, actor, tenant_id, shp_d["id"]),
        )
        out = {"applied": True, "duplicate": False, "tracking_no": trk, "status": mapped_status}
        if mapped_status == "DELIVERED":
            out["cod_journal_entry_id"] = post_cod_delivery_clearing(c, tenant_id, shp_d, dict(car), actor=actor)
            out["capi"] = enqueue_purchase_conversion(
                tenant_id,
                order_id=shp_d["order_id"],
                order_no=str(payload.get("order_no") or shp_d["order_id"]),
                amount=shp_d["cod_amount"],
                currency=shp_d["currency"],
                customer_phone=payload.get("customer_phone"),
                campaign_id=payload.get("campaign_id"),
                cur=c,
            )
        elif mapped_status == "RTO":
            out["rto"] = post_rto_accounting_and_restock(c, tenant_id, shp_d, dict(car), payload, actor=actor)
        return out
