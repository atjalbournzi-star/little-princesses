# services/marketing-growth/repository_social.py
# Isolated Persistence for Comments, Conversations, Messages & Webhook Events (marketing.* ONLY)
# Architectural Standards: Strictly <= 220 lines per file

import json
import time
from db import get_marketing_cursor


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


def list_webhooks(limit: int = 100) -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT event_id, platform, event_type, status, error, retry_count, idempotency_key,
                   received_at, processed_at
            FROM marketing.raw_platform_events
            ORDER BY received_at DESC
            LIMIT %s;
        """, (max(1, min(int(limit or 100), 500)),))
        return [dict(r) for r in (cur.fetchall() or [])]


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
