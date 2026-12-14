# services/pg/pg_marketing_queries.py
# Unified marketing.* Schema Repository for erp-core fallback routes (Zero public.* duplication)

from contextlib import nullcontext
from decimal import Decimal, InvalidOperation
import hashlib
import json
import uuid
from .db_pool import get_db_cursor

_PG_REC_STATES = {'approve_recommendation': 'approved', 'dismiss_recommendation': 'dismissed', 'reject_recommendation': 'rejected'}
_PG_CAMP_STATES = {'pause_campaign': 'متوقف', 'activate_campaign': 'نشط', 'complete_campaign': 'مكتمل'}
_SQL_LIST_CAMPAIGNS = (
    "SELECT c.*, COALESCE(c.product_name_snapshot, '') AS product_name "
    "FROM marketing.campaigns c ORDER BY c.created_at DESC;"
)
_SQL_LIST_CONTENT = (
    "SELECT c.*, COALESCE(c.product_name_snapshot, '') AS product_name, cmp.campaign_name "
    "FROM marketing.content c LEFT JOIN marketing.campaigns cmp ON c.campaign_id = cmp.campaign_id "
    "ORDER BY c.created_at DESC;"
)


def _to_dec_pair(data: dict):
    vals = []
    for keys in (('budget',), ('actual_spend', 'spend')):
        raw = next((data.get(k) for k in keys if data.get(k) is not None), None)
        txt = '' if raw is None else str(raw).strip()
        try:
            vals.append(Decimal(txt) if txt else Decimal('0'))
        except (InvalidOperation, ValueError):
            vals.append(Decimal('0'))
    return vals[0], vals[1]


def _fetch_all_rows(sql):
    with get_db_cursor(commit=False) as cur:
        cur.execute(sql)
        return [dict(r) for r in (cur.fetchall() or [])]


def get_marketing_platforms_pg():
    return _fetch_all_rows("SELECT * FROM marketing.marketing_platforms ORDER BY platform_name ASC;")


def get_capability_matrix_pg():
    return _fetch_all_rows("SELECT * FROM marketing.capability_matrix ORDER BY platform ASC;")


def list_campaigns_pg():
    return _fetch_all_rows(_SQL_LIST_CAMPAIGNS)


def save_campaign_pg(data, cur=None):
    cid = str(data.get('campaign_id') or '').strip() or f"CAMP-{uuid.uuid4().hex[:8].upper()}"
    ccode = str(data.get('campaign_code') or cid).strip()
    bud, spd = _to_dec_pair(data)
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        c.execute(
            """
            INSERT INTO marketing.campaigns (
                campaign_id, campaign_code, campaign_name, platform, status, budget, actual_spend, roas, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (campaign_id) DO UPDATE SET
                campaign_name = EXCLUDED.campaign_name,
                platform = EXCLUDED.platform,
                status = EXCLUDED.status,
                budget = EXCLUDED.budget,
                actual_spend = EXCLUDED.actual_spend,
                roas = CASE WHEN EXCLUDED.actual_spend > 0
                            THEN ROUND(COALESCE(marketing.campaigns.revenue_achieved, 0) / EXCLUDED.actual_spend, 2)
                            ELSE 0 END,
                updated_at = CURRENT_TIMESTAMP
            RETURNING *;
            """,
            (cid, ccode, data.get('campaign_name', 'حملة جديدة'), data.get('platform', 'Instagram'), data.get('status', 'draft'), bud, spd),
        )
        return dict(c.fetchone() or {})


def list_content_pg():
    return _fetch_all_rows(_SQL_LIST_CONTENT)


def get_marketing_dashboard_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT COUNT(*) AS total_campaigns, COALESCE(SUM(actual_spend), 0) AS total_spend, "
            "COALESCE(SUM(revenue_achieved), 0) AS total_revenue, COALESCE(SUM(sales_count), 0) AS total_orders "
            "FROM marketing.campaigns;"
        )
        return dict(cur.fetchone() or {})


def get_marketing_ai_analysis_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(budget), 0) AS budget, COALESCE(SUM(actual_spend), 0) AS spend FROM marketing.campaigns;")
        s = dict(cur.fetchone() or {})
    cnt, bud, spd = int(s.get('cnt') or 0), float(s.get('budget') or 0), float(s.get('spend') or 0)
    util = round((spd / bud) * 100, 1) if bud > 0 else 0.0
    summary = f"إجمالي الحملات: {cnt} | نسبة استهلاك الميزانية: {util}%" if cnt else "لا توجد حملات كافية للتحليل بعد"
    recs = [] if cnt == 0 else ([f"تنبيه: تجاوز الإنفاق {util}% من الميزانية المرصودة"] if util > 90 else [])
    return {'success': True, 'summary': summary, 'recommendations': recs, 'metrics': {'total_campaigns': cnt, 'budget': bud, 'spend': spd, 'utilization_pct': util}}


def record_social_webhook_pg(payload: dict, idem_key: str = '', cur=None) -> dict:
    raw_json = json.dumps(payload or {}, sort_keys=True, ensure_ascii=False)
    clean_idem = str(idem_key or '').strip() or f"core-wh-{hashlib.sha256(raw_json.encode('utf-8')).hexdigest()}"
    platform = str((payload or {}).get('platform') or (payload or {}).get('object') or 'WhatsApp Business').strip()
    ev_type = str((payload or {}).get('event_type') or 'incoming_message').strip()
    ev_id = f"WH-{uuid.uuid4().hex[:12].upper()}"
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        c.execute(
            "INSERT INTO marketing.raw_platform_events (event_id, platform, event_type, payload, status, idempotency_key) "
            "VALUES (%s, %s, %s, %s::jsonb, 'queued', %s) ON CONFLICT (tenant_id, idempotency_key) DO NOTHING RETURNING *;",
            (ev_id, platform, ev_type, raw_json, clean_idem),
        )
        row = c.fetchone()
        if row:
            return {'duplicate': False, 'event': dict(row), 'idempotency_key': clean_idem}
        c.execute("SELECT * FROM marketing.raw_platform_events WHERE idempotency_key = %s LIMIT 1;", (clean_idem,))
        return {'duplicate': True, 'event': dict(c.fetchone() or {}), 'idempotency_key': clean_idem}


def get_marketing_ai_insights_pg(cur=None) -> list:
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=False)
    items = []
    with ctx as c:
        c.execute("SELECT rec_id, title, recommendation, category, confidence, status FROM marketing.ai_recommendations ORDER BY created_at DESC LIMIT 10;")
        items.extend({'source': 'recommendation', **dict(r)} for r in (c.fetchall() or []))
        c.execute("SELECT sentiment, COUNT(*) AS count FROM marketing.ai_comment_nlp GROUP BY sentiment ORDER BY count DESC;")
        sent = [dict(r) for r in (c.fetchall() or [])]
        if sent:
            items.append({'source': 'nlp_sentiment', 'breakdown': sent})
    return items


def execute_marketing_ai_action_pg(data: dict, cur=None) -> dict:
    act = str((data or {}).get('action') or '').strip().lower()
    if not act:
        raise ValueError('نوع الإجراء التسويقي (action) مطلوب')
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        if act in _PG_REC_STATES:
            rid = str(data.get('rec_id') or data.get('target_id') or '').strip()
            if not rid:
                raise ValueError('معرف التوصية (rec_id) مطلوب')
            c.execute("UPDATE marketing.ai_recommendations SET status = %s WHERE rec_id = %s RETURNING *;", (_PG_REC_STATES[act], rid))
            row = c.fetchone()
            if not row:
                raise ValueError(f'التوصية غير موجودة: {rid}')
            return {'action': act, 'status': row['status'], 'record': dict(row)}
        if act in _PG_CAMP_STATES:
            cid = str(data.get('campaign_id') or data.get('target_id') or '').strip()
            if not cid:
                raise ValueError('معرف الحملة (campaign_id) مطلوب')
            c.execute("UPDATE marketing.campaigns SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE campaign_id = %s RETURNING *;", (_PG_CAMP_STATES[act], cid))
            row = c.fetchone()
            if not row:
                raise ValueError(f'الحملة غير موجودة: {cid}')
            return {'action': act, 'status': row['status'], 'record': dict(row)}
    raise ValueError(f'إجراء غير مدعوم: {act}')
