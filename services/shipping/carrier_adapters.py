# services/shipping/carrier_adapters.py
# Wave ECO1B: Pluggable Carrier Registry (Local, SMSA, Aramex, J&T), Status Normalization & HMAC Guard (<= 220L)

import hashlib
import hmac
import secrets

VALID_SHIPMENT_STATUSES = frozenset(("CREATED", "PICKED_UP", "IN_TRANSIT", "DELIVERED", "RTO"))

CARRIER_PROFILES = {
    "local": {"prefix": "LPL", "waybill_base": "https://track.littleprincesses.local/wb/"},
    "smsa": {"prefix": "SMSA", "waybill_base": "https://track.smsaexpress.com/awb/"},
    "aramex": {"prefix": "ARMX", "waybill_base": "https://www.aramex.com/track/results?ShipmentNumber="},
    "jt": {"prefix": "JTE", "waybill_base": "https://www.jtexpress.sa/track?billcode="},
}

STATUS_TRANSITION_ORDER = {
    "CREATED": 0,
    "PICKED_UP": 1,
    "IN_TRANSIT": 2,
    "DELIVERED": 3,
    "RTO": 3,
}

_CARRIER_STATUS_MAP = {
    "created": "CREATED", "label_created": "CREATED", "manifested": "CREATED",
    "picked_up": "PICKED_UP", "pickup": "PICKED_UP", "collected": "PICKED_UP",
    "in_transit": "IN_TRANSIT", "out_for_delivery": "IN_TRANSIT", "departed": "IN_TRANSIT", "hub_scan": "IN_TRANSIT",
    "delivered": "DELIVERED", "pod": "DELIVERED", "cod_collected": "DELIVERED",
    "rto": "RTO", "returned": "RTO", "return_to_origin": "RTO", "refused": "RTO", "undeliverable": "RTO",
}


def normalize_adapter_type(adapter_type: str) -> str:
    kind = str(adapter_type or "local").strip().lower()
    if kind not in CARRIER_PROFILES:
        raise ValueError(f"Unsupported shipping adapter_type: {kind}")
    return kind


def normalize_carrier_status(raw_status: str) -> str:
    key = str(raw_status or "").strip().lower().replace("-", "_").replace(" ", "_")
    mapped = _CARRIER_STATUS_MAP.get(key)
    if not mapped:
        raise ValueError(f"Unsupported carrier status event: {raw_status}")
    return mapped


def can_transition_status(current_status: str, next_status: str) -> bool:
    cur_s = str(current_status or "CREATED").strip().upper()
    nxt_s = str(next_status or "").strip().upper()
    if cur_s == nxt_s:
        return True
    if cur_s in ("DELIVERED", "RTO"):
        return False
    return STATUS_TRANSITION_ORDER.get(nxt_s, -1) >= STATUS_TRANSITION_ORDER.get(cur_s, 0)


def build_waybill_stub(adapter_type: str, order_id: str, tracking_no: str | None = None) -> dict:
    kind = normalize_adapter_type(adapter_type)
    prof = CARRIER_PROFILES[kind]
    trk = str(tracking_no or "").strip() or f"{prof['prefix']}-{secrets.token_hex(5).upper()}"
    return {
        "adapter_type": kind,
        "order_id": str(order_id).strip(),
        "tracking_no": trk,
        "waybill_url": f"{prof['waybill_base']}{trk}",
    }


def compute_webhook_signature(secret: str, raw_body: bytes) -> str:
    if not secret:
        raise ValueError("Webhook signing secret is not configured.")
    return hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()


def verify_webhook_signature(secret: str, raw_body: bytes, provided_sig: str) -> bool:
    sig = str(provided_sig or "").strip()
    if sig.lower().startswith("sha256="):
        sig = sig[7:].strip()
    if not secret or not sig:
        return False
    expected = compute_webhook_signature(secret, raw_body)
    return hmac.compare_digest(expected.lower(), sig.lower())
