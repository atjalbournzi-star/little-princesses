# services/marketing-growth/repository_social.py
# Isolated Persistence for Comments, Conversations, Messages & Webhook Events (marketing.* ONLY)
# Architectural Standards: Strictly <= 220 lines per file

import json
import time
import uuid
from db import get_marketing_cursor, fetch_marketing_rows, fetch_marketing_with_children


_SQL_LIST_COMMENTS = """
    SELECT cm.*, COALESCE(cm.customer_name_snapshot, '') AS customer_name, cnt.caption AS content_caption
    FROM marketing.comments cm
    LEFT JOIN marketing.content cnt ON cm.content_id = cnt.content_id
    ORDER BY cm.created_at DESC;
"""


def list_comments() -> list:
    return fetch_marketing_rows(_SQL_LIST_COMMENTS)


_SQL_LIST_CONVERSATIONS = """
    SELECT conv.*,
           COALESCE(conv.customer_name_snapshot, '') AS customer_name,
           COALESCE(conv.customer_phone_snapshot, '') AS customer_phone
    FROM marketing.conversations conv
    ORDER BY conv.last_message_at DESC;
"""
_SQL_CONV_MESSAGES = "SELECT * FROM marketing.messages WHERE conversation_id = %s ORDER BY timestamp ASC;"


def list_conversations() -> list:
    return fetch_marketing_with_children(_SQL_LIST_CONVERSATIONS, _SQL_CONV_MESSAGES, 'conversation_id', 'messages')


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


def record_webhook_event(platform: str, event_type: str, payload: dict, idempotency_key: str, tenant_id: str = None) -> dict:
    """Atomically records an incoming webhook event scoped to verified tenant_id."""
    event_id = f"EVT-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"
    with get_marketing_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute("""
            INSERT INTO marketing.raw_platform_events (
                event_id, platform, event_type, payload, status, idempotency_key
            ) VALUES (%s, %s, %s, %s::jsonb, 'queued', %s)
            ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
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
