# services/marketing-growth/repository_attribution.py
# Isolated Attribution Sync & Order Fact Ledger (marketing.* ONLY)
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
from db import get_marketing_cursor
from repository import _to_decimal

from decimal_utils import DEC_4, DEC_2, quantize_4 as _q4


def _parse_strict_decimal(val) -> Decimal:
    if isinstance(val, bool):
        raise ValueError('Invalid monetary amount: boolean not allowed')
    try:
        d = Decimal(str(val).strip())
    except (InvalidOperation, ValueError):
        raise ValueError('Invalid monetary amount: must be a valid decimal')
    if not d.is_finite() or d < 0:
        raise ValueError('Invalid monetary amount: must be finite and non-negative')
    return d.quantize(DEC_4, rounding=ROUND_HALF_UP)


def sync_attribution_event(payload: dict, idempotency_key: str) -> dict:
    """Atomically records an order attribution event with DB-backed idempotency & zero double-count."""
    req_hash = hashlib.sha256(json.dumps(payload or {}, sort_keys=True, default=str).encode('utf-8')).hexdigest()
    camp_ref = str(payload.get('campaign_id') or '').strip()
    order_id = str(payload.get('order_id') or '').strip()
    order_no = str(payload.get('order_no') or order_id).strip()
    cust_id = str(payload.get('customer_id') or '').strip() or None
    event_status = str(payload.get('event_type') or 'order_created').strip()
    curr = str(payload.get('currency') or 'YER').strip()
    raw_rev = payload.get('attributed_revenue') if payload.get('attributed_revenue') is not None else (
        payload.get('base_amount') if payload.get('base_amount') is not None else (
            payload.get('total_amount') if payload.get('total_amount') is not None else '0'
        )
    )
    amount = _parse_strict_decimal(raw_rev)
    if not camp_ref or not order_id:
        raise ValueError('campaign_id and order_id are required')

    with get_marketing_cursor(commit=True) as cur:
        cur.execute("SELECT request_hash, status_code, response_json FROM marketing.attribution_sync_log WHERE idempotency_key = %s;", (idempotency_key,))
        logged = cur.fetchone()
        if logged:
            if logged['request_hash'] != req_hash:
                return {'conflict': True, 'status_code': 409, 'error': 'Idempotency-Key payload mismatch'}
            resp = dict(logged['response_json'] or {})
            resp['duplicate'] = True
            return {'conflict': False, 'status_code': int(logged['status_code'] or 200), 'body': resp}

        cur.execute("SELECT campaign_id, actual_spend, budget FROM marketing.campaigns WHERE campaign_id = %s OR campaign_code = %s LIMIT 1 FOR UPDATE;", (camp_ref, camp_ref))
        camp = cur.fetchone()
        if not camp:
            body = {'success': True, 'synced': False, 'campaign_id': camp_ref, 'order_id': order_id, 'reason': 'campaign_not_found'}
            cur.execute("INSERT INTO marketing.attribution_sync_log (idempotency_key, request_hash, status_code, response_json) VALUES (%s, %s, 200, %s::jsonb) ON CONFLICT DO NOTHING;", (idempotency_key, req_hash, json.dumps(body)))
            return {'conflict': False, 'status_code': 200, 'body': body}

        real_cid = camp['campaign_id']
        cur.execute("""
            INSERT INTO marketing.attribution_order_facts (order_id, order_no, campaign_id, customer_id, attributed_revenue, currency, event_status, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (order_id) DO UPDATE SET
                campaign_id = EXCLUDED.campaign_id, attributed_revenue = EXCLUDED.attributed_revenue,
                event_status = EXCLUDED.event_status, updated_at = CURRENT_TIMESTAMP;
        """, (order_id, order_no, real_cid, cust_id, amount, curr, event_status))

        cur.execute("""
            SELECT COUNT(*) AS cnt, COALESCE(SUM(attributed_revenue), 0) AS rev
            FROM marketing.attribution_order_facts
            WHERE campaign_id = %s AND event_status NOT IN ('cancelled', 'returned');
        """, (real_cid,))
        agg = dict(cur.fetchone() or {})
        cnt, rev = int(agg.get('cnt') or 0), _q4(agg.get('rev'))
        spend = _q4(camp.get('actual_spend'))
        roas = (rev / spend).quantize(DEC_2, rounding=ROUND_HALF_UP) if spend > 0 else Decimal('0.00')

        cur.execute("""
            INSERT INTO marketing.attribution_records (campaign_id, model_type, attributed_revenue, attributed_orders, data_source, calculated_at)
            VALUES (%s, 'Last-Touch', %s, %s, 'Actual', CURRENT_TIMESTAMP)
            ON CONFLICT (tenant_id, campaign_id, model_type) DO UPDATE SET
                attributed_revenue = EXCLUDED.attributed_revenue, attributed_orders = EXCLUDED.attributed_orders,
                data_source = 'Actual', calculated_at = CURRENT_TIMESTAMP;
        """, (real_cid, rev, cnt))
        cur.execute("""
            UPDATE marketing.campaigns
            SET sales_count = %s, revenue_achieved = %s, roas = %s, updated_at = CURRENT_TIMESTAMP
            WHERE campaign_id = %s;
        """, (cnt, rev, roas, real_cid))

        body = {
            'success': True, 'synced': True, 'duplicate': False, 'campaign_id': real_cid, 'order_id': order_id,
            'attributed_orders': cnt, 'attributed_revenue': str(rev), 'actual_roas': str(roas),
        }
        cur.execute("INSERT INTO marketing.attribution_sync_log (idempotency_key, request_hash, status_code, response_json) VALUES (%s, %s, 200, %s::jsonb) ON CONFLICT DO NOTHING;", (idempotency_key, req_hash, json.dumps(body)))
        return {'conflict': False, 'status_code': 200, 'body': body}
