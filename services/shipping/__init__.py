# services/shipping/__init__.py
# Wave ECO1B: Pluggable Shipping Carrier Adapters & HMAC Webhook Verification

from services.shipping.carrier_adapters import (
    CARRIER_PROFILES,
    VALID_SHIPMENT_STATUSES,
    build_waybill_stub,
    compute_webhook_signature,
    normalize_carrier_status,
    verify_webhook_signature,
)

__all__ = [
    "CARRIER_PROFILES",
    "VALID_SHIPMENT_STATUSES",
    "build_waybill_stub",
    "compute_webhook_signature",
    "normalize_carrier_status",
    "verify_webhook_signature",
]
