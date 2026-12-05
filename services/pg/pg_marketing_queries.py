# services/pg/pg_marketing_queries.py
# Marketing Platforms, Campaigns, Content & AI Summary Persistence Repository

import uuid
from .db_pool import get_db_cursor


def get_marketing_platforms_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing_platforms ORDER BY platform_name ASC")
        return cur.fetchall()


def get_capability_matrix_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM capability_matrix ORDER BY platform ASC")
        return cur.fetchall()


def list_campaigns_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            """
            SELECT c.*, p.model_name as product_name
            FROM campaigns c
            LEFT JOIN products p ON c.product_id = p.id
            ORDER BY c.created_at DESC
            """
        )
        return cur.fetchall()


def save_campaign_pg(data):
    with get_db_cursor(commit=True) as cur:
        cid = data.get('campaign_id') or f"CAMP-{uuid.uuid4().hex[:8].upper()}"
        cur.execute(
            """
            INSERT INTO campaigns (campaign_id, campaign_name, platform, status, budget, actual_spend, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (campaign_id) DO UPDATE SET
                campaign_name = EXCLUDED.campaign_name,
                platform = EXCLUDED.platform,
                status = EXCLUDED.status,
                budget = EXCLUDED.budget,
                actual_spend = EXCLUDED.actual_spend
            RETURNING *
            """,
            (
                cid,
                data.get('campaign_name', 'حملة جديدة'),
                data.get('platform', 'Instagram'),
                data.get('status', 'draft'),
                float(data.get('budget', 0)),
                float(data.get('spend', 0) or data.get('actual_spend', 0)),
            ),
        )
        return cur.fetchone()


def list_content_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            """
            SELECT c.*, p.model_name as product_name, cmp.campaign_name
            FROM content c
            LEFT JOIN products p ON c.product_id = p.id
            LEFT JOIN campaigns cmp ON (c.campaign_id = cmp.campaign_id)
            ORDER BY c.created_at DESC
            """
        )
        return cur.fetchall()


def get_marketing_dashboard_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) as total_campaigns, COALESCE(SUM(actual_spend), 0) as total_spend FROM campaigns")
        return cur.fetchone() or {}


def get_marketing_ai_analysis_pg():
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(budget), 0) AS budget, COALESCE(SUM(actual_spend), 0) AS spend FROM campaigns")
        s = cur.fetchone() or {}
    cnt, bud, spd = int(s.get('cnt') or 0), float(s.get('budget') or 0), float(s.get('spend') or 0)
    util = round((spd / bud) * 100, 1) if bud > 0 else 0.0
    summary = f"إجمالي الحملات: {cnt} | نسبة استهلاك الميزانية: {util}%" if cnt else "لا توجد حملات كافية للتحليل بعد"
    recs = [] if cnt == 0 else ([f"تنبيه: تجاوز الإنفاق {util}% من الميزانية المرصودة"] if util > 90 else [])
    return {'success': True, 'summary': summary, 'recommendations': recs, 'metrics': {'total_campaigns': cnt, 'budget': bud, 'spend': spd, 'utilization_pct': util}}
