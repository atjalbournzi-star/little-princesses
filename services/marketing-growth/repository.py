# services/marketing-growth/repository.py
# Isolated Persistence Layer for marketing.* Schema ONLY (16 tables)
# Strictly ZERO LEFT JOIN with public.products or public.customers (uses Snapshots & IDs).
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, InvalidOperation
import json
import time
from db import get_marketing_cursor


def _to_decimal(val, default='0') -> Decimal:
    try:
        return Decimal(str(val if val is not None and str(val).strip() != '' else default))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def list_platforms() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.marketing_platforms ORDER BY platform_name ASC;")
        return [dict(r) for r in (cur.fetchall() or [])]


def list_capability_matrix() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.capability_matrix ORDER BY platform ASC;")
        return [dict(r) for r in (cur.fetchall() or [])]


def list_campaigns() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT c.*, COALESCE(c.product_name_snapshot, '') AS product_name
            FROM marketing.campaigns c
            ORDER BY c.created_at DESC;
        """)
        return [dict(r) for r in (cur.fetchall() or [])]


def upsert_campaign(data: dict) -> dict:
    cid = str(data.get('campaign_id') or '').strip() or f"CAMP-{int(time.time() * 1000)}"
    name = str(data.get('campaign_name') or data.get('name') or 'حملة جديدة').strip()
    platform = str(data.get('platform') or 'Instagram').strip()
    status = str(data.get('status') or 'draft').strip()
    product_id = str(data.get('product_id') or '').strip() or None
    product_snapshot = str(data.get('product_name_snapshot') or data.get('product_name') or '').strip() or None
    budget = _to_decimal(data.get('budget'), '0')
    actual_spend = _to_decimal(data.get('actual_spend') if data.get('actual_spend') is not None else data.get('spend'), '0')

    with get_marketing_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO marketing.campaigns (
                campaign_id, campaign_name, platform, product_id, product_name_snapshot,
                status, budget, actual_spend, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (campaign_id) DO UPDATE SET
                campaign_name = EXCLUDED.campaign_name,
                platform = EXCLUDED.platform,
                product_id = COALESCE(EXCLUDED.product_id, marketing.campaigns.product_id),
                product_name_snapshot = COALESCE(EXCLUDED.product_name_snapshot, marketing.campaigns.product_name_snapshot),
                status = EXCLUDED.status,
                budget = EXCLUDED.budget,
                actual_spend = EXCLUDED.actual_spend,
                updated_at = CURRENT_TIMESTAMP
            RETURNING *;
        """, (cid, name, platform, product_id, product_snapshot, status, budget, actual_spend))
        row = cur.fetchone()
        return dict(row) if row else {}


def list_content() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT c.*, COALESCE(c.product_name_snapshot, '') AS product_name, cmp.campaign_name
            FROM marketing.content c
            LEFT JOIN marketing.campaigns cmp ON c.campaign_id = cmp.campaign_id
            ORDER BY c.created_at DESC;
        """)
        return [dict(r) for r in (cur.fetchall() or [])]


def list_comments() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT cm.*, COALESCE(cm.customer_name_snapshot, '') AS customer_name, cnt.caption AS content_caption
            FROM marketing.comments cm
            LEFT JOIN marketing.content cnt ON cm.content_id = cnt.content_id
            ORDER BY cm.created_at DESC;
        """)
        return [dict(r) for r in (cur.fetchall() or [])]


def list_conversations() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT conv.*,
                   COALESCE(conv.customer_name_snapshot, '') AS customer_name,
                   COALESCE(conv.customer_phone_snapshot, '') AS customer_phone
            FROM marketing.conversations conv
            ORDER BY conv.last_message_at DESC;
        """)
        convs = [dict(r) for r in (cur.fetchall() or [])]
        for conv in convs:
            cur.execute(
                "SELECT * FROM marketing.messages WHERE conversation_id = %s ORDER BY timestamp ASC;",
                (conv['conversation_id'],),
            )
            conv['messages'] = [dict(m) for m in (cur.fetchall() or [])]
        return convs


def get_dashboard_stats() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT COUNT(*) AS total_campaigns,
                   COALESCE(SUM(budget), 0) AS total_budget,
                   COALESCE(SUM(actual_spend), 0) AS total_spend
            FROM marketing.campaigns;
        """)
        stats = dict(cur.fetchone() or {})
        cur.execute("SELECT COUNT(*) AS cnt FROM marketing.marketing_platforms WHERE status = 'connected';")
        stats['connected_platforms'] = int((cur.fetchone() or {}).get('cnt') or 0)
        return stats


def record_webhook_event(platform: str, event_type: str, payload: dict, idempotency_key: str) -> dict:
    """Atomically records an incoming webhook event with unique idempotency_key."""
    event_id = f"EVT-{int(time.time() * 1000)}"
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO marketing.raw_platform_events (
                event_id, platform, event_type, payload, status, idempotency_key
            ) VALUES (%s, %s, %s, %s::jsonb, 'queued', %s)
            ON CONFLICT (idempotency_key) DO NOTHING
            RETURNING event_id, platform, event_type, status, idempotency_key;
        """, (event_id, platform, event_type, json.dumps(payload, ensure_ascii=False), idempotency_key))
        inserted = cur.fetchone()
        if inserted:
            return {'duplicate': False, 'event': dict(inserted)}
        cur.execute("""
            SELECT event_id, platform, event_type, status, idempotency_key
            FROM marketing.raw_platform_events
            WHERE idempotency_key = %s LIMIT 1;
        """, (idempotency_key,))
        existing = cur.fetchone()
        return {'duplicate': True, 'event': dict(existing) if existing else {'idempotency_key': idempotency_key}}
