# services/marketing-growth/repository.py
# Isolated Persistence Layer for marketing.* Schema ONLY
# Strictly ZERO LEFT JOIN with public.products or public.customers (uses Snapshots & IDs).
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, InvalidOperation
import json
import time
import uuid
from db import get_marketing_cursor


def _to_decimal(val, default='0') -> Decimal:
    try:
        return Decimal(str(val if val is not None and str(val).strip() != '' else default))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def _to_int(val, default=0) -> int:
    try:
        return max(0, int(Decimal(str(val if val is not None and str(val).strip() != '' else default))))
    except (InvalidOperation, ValueError):
        return default


def list_platforms() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.marketing_platforms ORDER BY platform_name ASC;")
        return [dict(r) for r in (cur.fetchall() or [])]


def create_platform(data: dict) -> dict:
    p_name = str(data.get('platform_name') or '').strip()
    if not p_name:
        raise ValueError('platform_name is required')
    p_id = str(data.get('platform_id') or '').strip() or f"plat_{uuid.uuid4().hex[:8]}"
    p_type = str(data.get('platform_type') or 'social').strip()
    acc_name = str(data.get('account_name') or '').strip()
    acc_id = str(data.get('account_id') or '').strip()
    status = str(data.get('status') or 'disconnected').strip()
    wh_status = str(data.get('webhook_status') or ('active' if status == 'connected' else 'inactive')).strip()
    perms = json.dumps(data.get('permissions') if isinstance(data.get('permissions'), list) else [], ensure_ascii=False)
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO marketing.marketing_platforms (
                platform_id, platform_name, platform_type, account_name, account_id,
                status, permissions, webhook_status, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (platform_name) DO UPDATE SET
                platform_type = COALESCE(NULLIF(EXCLUDED.platform_type, ''), marketing.marketing_platforms.platform_type),
                account_name = COALESCE(NULLIF(EXCLUDED.account_name, ''), marketing.marketing_platforms.account_name),
                account_id = COALESCE(NULLIF(EXCLUDED.account_id, ''), marketing.marketing_platforms.account_id),
                status = EXCLUDED.status,
                webhook_status = EXCLUDED.webhook_status,
                updated_at = CURRENT_TIMESTAMP
            RETURNING *;
        """, (p_id, p_name, p_type, acc_name, acc_id, status, perms, wh_status))
        return dict(cur.fetchone() or {})


def update_platform(platform_id: str, data: dict) -> dict:
    target = str(platform_id or data.get('platform_id') or data.get('platform_name') or '').strip()
    if not target:
        raise ValueError('platform_id is required')
    updates, params = ['updated_at = CURRENT_TIMESTAMP'], []
    for col in ('status', 'account_name', 'account_id', 'webhook_status', 'platform_type'):
        if col in data and data[col] is not None:
            updates.append(f"{col} = %s")
            params.append(str(data[col]).strip())
    if 'status' in data and 'webhook_status' not in data:
        updates.append("webhook_status = %s")
        params.append('active' if str(data['status']).strip() == 'connected' else 'inactive')
    params.extend([target, target])
    with get_marketing_cursor(commit=True) as cur:
        cur.execute(
            f"UPDATE marketing.marketing_platforms SET {', '.join(updates)} "
            "WHERE platform_id = %s OR platform_name = %s RETURNING *;",
            tuple(params),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f'Platform not found: {target}')
        return dict(row)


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
    c_code = str(data.get('campaign_code') or cid).strip()
    name = str(data.get('campaign_name') or data.get('name') or 'حملة جديدة').strip()
    platform = str(data.get('platform') or 'Instagram').strip()
    objective = str(data.get('objective') or 'مبيعات مباشرة').strip()
    status = str(data.get('status') or 'نشط').strip()
    product_id = str(data.get('product_id') or '').strip() or None
    product_snapshot = str(data.get('product_name_snapshot') or data.get('product_name') or '').strip() or None
    payment_acc = str(data.get('payment_account') or '').strip() or None
    start_date = str(data.get('start_date') or '').strip() or None
    end_date = str(data.get('end_date') or '').strip() or None
    notes = str(data.get('notes') or '').strip() or None
    budget = _to_decimal(data.get('budget'), '0')
    actual_spend = _to_decimal(data.get('actual_spend') if data.get('actual_spend') is not None else data.get('spend'), '0')
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO marketing.campaigns (
                campaign_id, campaign_code, campaign_name, platform, objective, product_id, product_name_snapshot,
                status, budget, actual_spend, start_date, end_date, payment_account, notes, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::date, %s::date, COALESCE(%s, '604'), %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (campaign_id) DO UPDATE SET
                campaign_name = EXCLUDED.campaign_name, platform = EXCLUDED.platform, objective = EXCLUDED.objective,
                product_id = COALESCE(EXCLUDED.product_id, marketing.campaigns.product_id),
                product_name_snapshot = COALESCE(EXCLUDED.product_name_snapshot, marketing.campaigns.product_name_snapshot),
                status = EXCLUDED.status, budget = EXCLUDED.budget, actual_spend = EXCLUDED.actual_spend,
                start_date = COALESCE(EXCLUDED.start_date, marketing.campaigns.start_date),
                end_date = COALESCE(EXCLUDED.end_date, marketing.campaigns.end_date),
                payment_account = COALESCE(EXCLUDED.payment_account, marketing.campaigns.payment_account),
                notes = COALESCE(EXCLUDED.notes, marketing.campaigns.notes), updated_at = CURRENT_TIMESTAMP
            RETURNING *;
        """, (cid, c_code, name, platform, objective, product_id, product_snapshot, status, budget, actual_spend, start_date, end_date, payment_acc, notes))
        return dict(cur.fetchone() or {})


def update_campaign(campaign_id: str, data: dict) -> dict:
    cid = str(campaign_id or data.get('campaign_id') or '').strip()
    if not cid:
        raise ValueError('campaign_id is required')
    updates, params = ['updated_at = CURRENT_TIMESTAMP'], []
    for col in ('campaign_name', 'platform', 'objective', 'status', 'payment_account', 'notes', 'product_id', 'product_name_snapshot'):
        if col in data:
            updates.append(f"{col} = %s")
            params.append(str(data[col]).strip() if data[col] is not None else None)
    for dcol in ('start_date', 'end_date'):
        if dcol in data:
            updates.append(f"{dcol} = %s::date")
            params.append(str(data[dcol]).strip() or None)
    if 'budget' in data:
        updates.append("budget = %s")
        params.append(_to_decimal(data['budget'], '0'))
    if 'actual_spend' in data or 'spend' in data:
        raw_sp = data.get('actual_spend') if 'actual_spend' in data else data.get('spend')
        updates.append("actual_spend = %s")
        params.append(_to_decimal(raw_sp, '0'))
    params.append(cid)
    with get_marketing_cursor(commit=True) as cur:
        cur.execute(f"UPDATE marketing.campaigns SET {', '.join(updates)} WHERE campaign_id = %s RETURNING *;", tuple(params))
        row = cur.fetchone()
        if not row:
            raise ValueError(f'Campaign not found: {cid}')
        return dict(row)


def list_content() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT c.*, COALESCE(c.product_name_snapshot, '') AS product_name, cmp.campaign_name
            FROM marketing.content c
            LEFT JOIN marketing.campaigns cmp ON c.campaign_id = cmp.campaign_id
            ORDER BY c.created_at DESC;
        """)
        rows = [dict(r) for r in (cur.fetchall() or [])]
        for row in rows:
            cur.execute("SELECT * FROM marketing.content_metrics WHERE content_id = %s ORDER BY metric_date DESC;", (row['content_id'],))
            row['metrics_history'] = [dict(m) for m in (cur.fetchall() or [])]
        return rows


def create_content(data: dict) -> dict:
    cnt_id = str(data.get('content_id') or '').strip() or f"CNT-{int(time.time() * 1000)}"
    platform = str(data.get('platform') or 'Instagram').strip()
    ctype = str(data.get('content_type') or 'Reel').strip()
    campaign_id = str(data.get('campaign_id') or '').strip() or None
    product_id = str(data.get('product_id') or '').strip() or None
    product_snap = str(data.get('product_name_snapshot') or data.get('product_name') or '').strip() or None
    caption = str(data.get('caption') or '').strip()
    media_url = str(data.get('media_url') or '').strip()
    status = str(data.get('status') or 'published').strip()
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("""
            INSERT INTO marketing.content (
                content_id, platform, content_type, product_id, product_name_snapshot,
                campaign_id, caption, media_url, publish_date, status, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            RETURNING *;
        """, (cnt_id, platform, ctype, product_id, product_snap, campaign_id, caption, media_url, status))
        row = dict(cur.fetchone() or {})
        reach = _to_int(data.get('reach'), _to_int(data.get('views'), 0))
        views = _to_int(data.get('views'), reach)
        likes, cmts = _to_int(data.get('likes'), 0), _to_int(data.get('comments'), 0)
        shares, saves = _to_int(data.get('shares'), 0), _to_int(data.get('saves'), 0)
        orders, rev = _to_int(data.get('orders'), 0), _to_decimal(data.get('revenue'), '0')
        if any([reach, views, likes, cmts, shares, saves, orders, rev]):
            cur.execute("""
                INSERT INTO marketing.content_metrics (content_id, metric_date, reach, views, likes, comments, shares, saves, orders, revenue)
                VALUES (%s, CURRENT_DATE, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *;
            """, (cnt_id, reach, views, likes, cmts, shares, saves, orders, rev))
            row['metrics_history'] = [dict(cur.fetchone() or {})]
        else:
            row['metrics_history'] = []
        return row


from repository_social import list_comments, list_conversations, list_webhooks, record_webhook_event  # noqa: E402,F401
from repository_analytics import get_dashboard_stats  # noqa: E402,F401
