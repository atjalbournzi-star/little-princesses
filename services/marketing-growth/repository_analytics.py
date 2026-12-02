# services/marketing-growth/repository_analytics.py
# Isolated Analytics, Weights, Attribution & Internal Sync Persistence (marketing.* ONLY)
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, ROUND_HALF_UP
from db import get_marketing_cursor
from repository import _to_decimal

DEC_4 = Decimal('0.0001')
DEC_2 = Decimal('0.01')


def _q4(val) -> Decimal:
    return _to_decimal(val, '0').quantize(DEC_4, rounding=ROUND_HALF_UP)


def _q2(val) -> Decimal:
    return _to_decimal(val, '0').quantize(DEC_2, rounding=ROUND_HALF_UP)


def get_dashboard_stats() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT COUNT(*) AS total_campaigns,
                   COUNT(*) FILTER (WHERE status IN ('نشط', 'active', 'Active')) AS active_campaigns,
                   COALESCE(SUM(budget), 0) AS total_budget,
                   COALESCE(SUM(actual_spend), 0) AS total_spend,
                   COALESCE(SUM(sales_count), 0) AS total_orders,
                   COALESCE(SUM(revenue_achieved), 0) AS total_revenue
            FROM marketing.campaigns;
        """)
        stats = dict(cur.fetchone() or {})
        cur.execute("SELECT COUNT(*) AS cnt FROM marketing.marketing_platforms WHERE status = 'connected';")
        stats['connected_platforms'] = int((cur.fetchone() or {}).get('cnt') or 0)
        cur.execute("""
            SELECT COALESCE(SUM(attributed_orders), 0) AS attr_orders,
                   COALESCE(SUM(attributed_revenue), 0) AS attr_revenue
            FROM marketing.attribution_records
            WHERE data_source = 'Actual';
        """)
        attr = dict(cur.fetchone() or {})
        spend = _q4(stats.get('total_spend'))
        rev = _q4(attr.get('attr_revenue') or stats.get('total_revenue'))
        stats['total_attributed_orders'] = int(attr.get('attr_orders') or stats.get('total_orders') or 0)
        stats['total_attributed_revenue'] = rev
        stats['actual_roas'] = (rev / spend).quantize(DEC_2, rounding=ROUND_HALF_UP) if spend > 0 else Decimal('0.00')
        return stats


def list_weights() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT weight_name, value, category FROM marketing.ai_scoring_weights ORDER BY id ASC;")
        rows = [dict(r) for r in (cur.fetchall() or [])]
        return {
            'items': rows,
            'map': {r['weight_name']: str(r['value']) for r in rows},
        }


def update_weights(payload: dict) -> dict:
    weights_in = payload.get('weights') if isinstance(payload.get('weights'), dict) else payload
    if not isinstance(weights_in, dict) or not weights_in:
        raise ValueError('weights dictionary is required')
    threshold_keys = {'hot_lead_min', 'high_intent_min', 'med_intent_min', 'low_intent_min'}
    with get_marketing_cursor(commit=True) as cur:
        updated = []
        for k, v in weights_in.items():
            name = str(k or '').strip()
            if not name or v is None or str(v).strip() == '':
                continue
            val = _q4(v)
            cat = 'intent_thresholds' if name in threshold_keys else 'engagement_quality'
            cur.execute("""
                INSERT INTO marketing.ai_scoring_weights (weight_name, value, category, updated_at)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (weight_name) DO UPDATE SET
                    value = EXCLUDED.value,
                    updated_at = CURRENT_TIMESTAMP
                RETURNING weight_name, value, category;
            """, (name, val, cat))
            updated.append(dict(cur.fetchone() or {}))
        return {'updated_count': len(updated), 'items': updated}


def get_nlp_comments() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT cm.comment_id, cm.platform, cm.text, cm.created_at,
                   COALESCE(cm.customer_name_snapshot, 'عميل') AS customer_name,
                   COALESCE(n.sentiment, 'Neutral') AS sentiment,
                   COALESCE(n.sentiment_cause, 'General') AS sentiment_cause,
                   COALESCE(n.intent_category, 'General Question') AS intent_category,
                   COALESCE(n.extracted_product, '') AS extracted_product,
                   COALESCE(n.extracted_color, '') AS extracted_color,
                   COALESCE(n.extracted_location, '') AS extracted_location,
                   COALESCE(n.dialect, 'Yemeni') AS dialect
            FROM marketing.comments cm
            LEFT JOIN marketing.ai_comment_nlp n ON cm.comment_id = n.comment_id
            ORDER BY cm.created_at DESC
            LIMIT 200;
        """)
        rows = [dict(r) for r in (cur.fetchall() or [])]
    total = len(rows)
    pos = sum(1 for r in rows if r['sentiment'] == 'Positive')
    neg = sum(1 for r in rows if r['sentiment'] == 'Negative')
    neu = max(0, total - pos - neg)
    summary = {
        'total': total,
        'positive_pct': round((pos / total) * 100, 1) if total else 0,
        'neutral_pct': round((neu / total) * 100, 1) if total else 0,
        'negative_pct': round((neg / total) * 100, 1) if total else 0,
    }
    return {'data': rows, 'summary': summary}


def get_intent_conversations() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT conv.conversation_id, conv.platform, conv.status, conv.last_message_at,
                   COALESCE(conv.customer_name_snapshot, 'عميل منصة') AS customer_name,
                   COALESCE(ci.intent_score, 0.00) AS intent_score,
                   COALESCE(ci.intent_bracket, 'General Interaction') AS intent_bracket,
                   COALESCE(ci.silent_high_intent, FALSE) AS silent_high_intent,
                   NULLIF(ci.lost_opportunity_reason, 'None') AS lost_opportunity_reason
            FROM marketing.conversations conv
            LEFT JOIN marketing.ai_conversation_intent ci ON conv.conversation_id = ci.conversation_id
            ORDER BY conv.last_message_at DESC
            LIMIT 100;
        """)
        return [dict(r) for r in (cur.fetchall() or [])]


def get_products_intelligence() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT COALESCE(NULLIF(product_id, ''), NULLIF(product_name_snapshot, ''), 'عام') AS id,
                   COALESCE(NULLIF(product_name_snapshot, ''), NULLIF(product_id, ''), 'منتج عام') AS model_name,
                   COALESCE(SUM(actual_spend), 0) AS ad_spend,
                   COALESCE(SUM(sales_count), 0) AS orders,
                   COALESCE(SUM(revenue_achieved), 0) AS revenue
            FROM marketing.campaigns
            GROUP BY 1, 2
            ORDER BY revenue DESC, ad_spend DESC;
        """)
        camps = [dict(r) for r in (cur.fetchall() or [])]
        cur.execute("""
            SELECT COALESCE(NULLIF(c.product_id, ''), NULLIF(c.product_name_snapshot, ''), 'عام') AS id,
                   COALESCE(SUM(cm.reach), 0) AS reach,
                   COALESCE(SUM(cm.saves), 0) AS saves,
                   COALESCE(SUM(cm.shares), 0) AS shares
            FROM marketing.content c
            LEFT JOIN marketing.content_metrics cm ON c.content_id = cm.content_id
            GROUP BY 1;
        """)
        cnt_map = {r['id']: dict(r) for r in (cur.fetchall() or [])}
    out = []
    for row in camps:
        pid = row['id']
        cm = cnt_map.get(pid, {})
        spend = _q4(row['ad_spend'])
        rev = _q4(row['revenue'])
        orders = int(row['orders'] or 0)
        roas = (rev / spend).quantize(DEC_2, rounding=ROUND_HALF_UP) if spend > 0 else Decimal('0.00')
        cac = (spend / orders).quantize(DEC_2, rounding=ROUND_HALF_UP) if orders > 0 else Decimal('0.00')
        out.append({
            'id': pid, 'model_name': row['model_name'],
            'reach': int(cm.get('reach') or 0), 'saves': int(cm.get('saves') or 0), 'shares': int(cm.get('shares') or 0),
            'orders': orders, 'revenue': rev, 'cogs': Decimal('0.0000'),
            'ad_spend': spend, 'profit': (rev - spend).quantize(DEC_4, rounding=ROUND_HALF_UP),
            'roas': roas, 'cac': cac, 'overall_score': min(100, int(float(roas) * 15) + orders * 5),
        })
    return out


def get_campaign_attribution() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.campaigns ORDER BY created_at DESC;")
        camps = [dict(r) for r in (cur.fetchall() or [])]
        cur.execute("SELECT * FROM marketing.attribution_records ORDER BY calculated_at DESC;")
        attrs = [dict(r) for r in (cur.fetchall() or [])]
    by_camp = {}
    for a in attrs:
        by_camp.setdefault(a['campaign_id'], {})[a['model_type']] = {
            'attributed_revenue': a['attributed_revenue'],
            'attributed_orders': a['attributed_orders'],
            'data_source': a['data_source'] or 'Actual',
        }
    return [{
        'campaign_id': c['campaign_id'], 'campaign_name': c['campaign_name'],
        'platform': c['platform'], 'budget': c['budget'], 'actual_spend': c['actual_spend'],
        'roas': c['roas'],
        'attribution_models': by_camp.get(c['campaign_id']) or {
            'Last-Touch': {'attributed_revenue': c['revenue_achieved'] or Decimal('0.0000'), 'attributed_orders': c['sales_count'] or 0, 'data_source': 'Actual'}
        },
    } for c in camps]
