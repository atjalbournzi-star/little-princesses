# services/pg/pg_marketing_bridge.py
# Non-Blocking / Fail-Open Post-Commit Attribution Bridge: erp-core -> marketing-growth (:5002)
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
import logging
import os
import threading
import urllib.request
import uuid

logger = logging.getLogger("LittlePrincesses_MarketingBridge")
DEC_4 = Decimal('0.0001')


def _to_dec_str(val) -> str:
    try:
        return str(Decimal(str(val if val not in (None, '') else 0)).quantize(DEC_4, rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return '0.0000'


def _post_attribution_worker(endpoint: str, body: bytes, idem_key: str, tenant_id: str = None):
    try:
        from services.security.token_auth import generate_service_token
        token = generate_service_token(
            'erp-core',
            scopes=['marketing:attribution:sync'],
            audience='marketing-growth',
            ttl_seconds=120,
            tenant_id=tenant_id,
        )
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {token}',
            'Idempotency-Key': idem_key,
            'X-Correlation-ID': uuid.uuid4().hex,
        }
        req = urllib.request.Request(endpoint, data=body, method='POST', headers=headers)
        if not req.full_url.lower().startswith(('http://', 'https://')): raise ValueError('Invalid bridge URL scheme')
        with urllib.request.urlopen(req, timeout=1.5) as resp:  # nosec B310
            resp.read()
    except Exception as exc:
        logger.debug("Marketing attribution bridge skipped (fail-open): %s", exc)


def notify_marketing_attribution_async(
    order_id: str,
    order_no: str,
    campaign_id: str,
    total_amount,
    currency: str = 'YER',
    base_amount=None,
    event_type: str = 'order_created',
    customer_id: str = None,
):
    """
    Fires a post-commit, non-blocking, fail-open HTTP notification (<= 2s timeout)
    with RS256 Service JWT + Idempotency-Key to marketing-growth.
    Never raises or blocks financial/order commits in erp-core.
    """
    cid = str(campaign_id or '').strip()
    oid = str(order_id or '').strip()
    if not cid or not oid:
        return
    try:
        base_url = (os.environ.get('MARKETING_SERVICE_URL') or 'http://127.0.0.1:5002').strip().rstrip('/')
        endpoint = f"{base_url}/api/v1/internal/marketing/attribution-sync"
        rev_str = _to_dec_str(base_amount if base_amount not in (None, '', 0, 0.0) else total_amount)
        payload = {
            'order_id': oid,
            'order_no': str(order_no or oid).strip(),
            'campaign_id': cid,
            'customer_id': str(customer_id or '').strip() or None,
            'attributed_revenue': rev_str,
            'currency': str(currency or 'YER').strip(),
            'event_type': str(event_type or 'order_created').strip(),
        }
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        digest = hashlib.sha256(body).hexdigest()[:12]
        from services.security.tenant_context import get_current_tenant_id
        active_tid = get_current_tenant_id()
        idem_key = f"attr-{event_type}-{oid}-{cid}-{digest}"
        t = threading.Thread(target=_post_attribution_worker, args=(endpoint, body, idem_key, active_tid), daemon=True)
        t.start()
    except Exception as exc:
        logger.debug("Marketing attribution bridge dispatch error (fail-open): %s", exc)
