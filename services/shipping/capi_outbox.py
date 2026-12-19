# services/shipping/capi_outbox.py
# Wave ECO1B: Server-Side Marketing Conversion API (Meta/Snapchat) via sync_outbox (<= 220L)

import hashlib
from datetime import UTC, datetime
from decimal import Decimal

from services.pg.pg_feature_flags import is_feature_enabled
from services.sync.outbox import enqueue_outbox_event


def hash_capi_pii(value: str | None) -> str | None:
    cleaned = str(value or "").strip().lower()
    if not cleaned:
        return None
    return hashlib.sha256(cleaned.encode()).hexdigest()


def enqueue_purchase_conversion(
    tenant_id: str,
    *,
    order_id: str,
    order_no: str,
    amount: Decimal | str,
    currency: str = "SAR",
    customer_phone: str | None = None,
    customer_email: str | None = None,
    campaign_id: str | None = None,
    sku_list: list | None = None,
    bypass_flag: bool = False,
    cur=None,
) -> dict:
    """Publishes a hashed, idempotent Purchase conversion event to sync_outbox for Meta/Snapchat ROAS."""
    if not bypass_flag and not is_feature_enabled(tenant_id, "marketing.capi_enabled", default=False, cur=cur):
        return {"enqueued": False, "reason": "FLAG_OFF"}

    amt_str = str(Decimal(str(amount or "0")).quantize(Decimal("0.01")))
    evt_id = f"capi-purchase-{order_id}"
    payload = {
        "event_name": "Purchase",
        "event_id": evt_id,
        "event_time": int(datetime.now(UTC).timestamp()),
        "action_source": "system_generated",
        "platforms": ["meta", "snapchat"],
        "custom_data": {
            "order_id": str(order_id),
            "order_no": str(order_no or order_id),
            "value": amt_str,
            "currency": str(currency or "SAR").strip().upper(),
            "campaign_id": str(campaign_id).strip() if campaign_id else None,
            "content_ids": [str(x) for x in (sku_list or []) if x],
        },
        "user_data": {
            "ph_sha256": hash_capi_pii(customer_phone),
            "em_sha256": hash_capi_pii(customer_email),
        },
    }
    rec = enqueue_outbox_event(
        entity_type="MARKETING_CAPI_PURCHASE",
        entity_id=str(order_id),
        operation="UPSERT",
        payload=payload,
        idempotency_key=f"capi:purchase:{order_id}",
        tenant_id=tenant_id,
        cur=cur,
    )
    return {"enqueued": True, "event_id": evt_id, "outbox_id": rec.get("id"), "status": rec.get("status")}
