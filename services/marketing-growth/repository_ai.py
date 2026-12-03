# services/marketing-growth/repository_ai.py
# Executive KPIs, Funnel, Daily Brief, Recommendations, Alerts, AI Chat & Manual Sync (marketing.* ONLY)
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, ROUND_HALF_UP
from db import get_marketing_cursor
from repository import _to_decimal
from repository_analytics import get_dashboard_stats, get_nlp_comments, get_products_intelligence

DEC_2 = Decimal('0.01')


def _timeframe_days(tf: str) -> int:
    return {'today': 1, '7d': 7, '30d': 30, '90d': 90}.get(str(tf or '30d').strip(), 30)


def get_executive_kpis(timeframe: str = '30d') -> dict:
    days = _timeframe_days(timeframe)
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT COALESCE(SUM(actual_spend), 0) AS ad_spend,
                   COALESCE(SUM(sales_count), 0) AS orders,
                   COALESCE(SUM(revenue_achieved), 0) AS revenue
            FROM marketing.campaigns
            WHERE created_at >= CURRENT_TIMESTAMP - (%s || ' days')::interval;
        """, (days,))
        c_row = dict(cur.fetchone() or {})
        cur.execute("""
            SELECT COALESCE(SUM(reach), 0) AS reach,
                   COALESCE(SUM(likes + comments + shares + saves), 0) AS engagement,
                   COALESCE(SUM(messages), 0) AS messages,
                   COALESCE(SUM(leads), 0) AS leads
            FROM marketing.content_metrics
            WHERE metric_date >= CURRENT_DATE - %s;
        """, (days,))
        m_row = dict(cur.fetchone() or {})
        cur.execute("""
            SELECT COUNT(*) AS convs,
                   COUNT(*) FILTER (WHERE COALESCE(ci.intent_score, 0) >= 70) AS hot_leads
            FROM marketing.conversations conv
            LEFT JOIN marketing.ai_conversation_intent ci ON conv.conversation_id = ci.conversation_id
            WHERE conv.started_at >= CURRENT_TIMESTAMP - (%s || ' days')::interval;
        """, (days,))
        cv_row = dict(cur.fetchone() or {})

    spend = _to_decimal(c_row.get('ad_spend'), '0')
    rev = _to_decimal(c_row.get('revenue'), '0')
    orders = int(c_row.get('orders') or 0)
    reach = int(m_row.get('reach') or 0)
    eng = int(m_row.get('engagement') or 0)
    msgs = max(int(m_row.get('messages') or 0), int(cv_row.get('convs') or 0))
    leads = max(int(m_row.get('leads') or 0), int(cv_row.get('hot_leads') or 0))
    roas = (rev / spend).quantize(DEC_2, rounding=ROUND_HALF_UP) if spend > 0 else Decimal('0.00')
    roi = (((rev - spend) / spend) * Decimal('100')).quantize(DEC_2, rounding=ROUND_HALF_UP) if spend > 0 else Decimal('0.00')
    cac = (spend / orders).quantize(DEC_2, rounding=ROUND_HALF_UP) if orders > 0 else Decimal('0.00')
    conv_rate = round((orders / max(reach, msgs, 1)) * 100, 2) if (orders > 0 and (reach > 0 or msgs > 0)) else 0
    return {
        'ad_spend': spend, 'reach': reach, 'engagement': eng, 'messages': msgs,
        'leads': leads, 'orders': orders, 'revenue': rev, 'gross_profit': (rev - spend),
        'roas': roas, 'roi': roi, 'cac': cac, 'conversion_rate': conv_rate,
    }


def get_funnel() -> list:
    kpis = get_executive_kpis('90d')
    base = max(kpis['reach'], 1)
    steps = [
        ('الوصول (Reach)', kpis['reach']),
        ('التفاعل (Engagement)', kpis['engagement']),
        ('المحادثات (Messages)', kpis['messages']),
        ('العملاء المحتملون (Leads)', kpis['leads']),
        ('الطلبات المؤكدة (Orders)', kpis['orders']),
    ]
    return [{'stage': s, 'count': cnt, 'pct': round((cnt / base) * 100, 1) if kpis['reach'] > 0 else 0} for s, cnt in steps]


def get_daily_brief() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.ai_daily_briefs ORDER BY brief_date DESC LIMIT 1;")
        row = cur.fetchone()
    stats = get_dashboard_stats()
    nlp = get_nlp_comments()
    prods = get_products_intelligence()
    top_prod = prods[0]['model_name'] if prods else '—'
    brief = dict(row) if row else {
        'performance_summary': (
            f"إجمالي الحملات: {stats.get('total_campaigns', 0)} | "
            f"الإنفاق الفعلي: {stats.get('total_spend', '0')} | "
            f"الطلبات المنسوبة: {stats.get('total_attributed_orders', 0)} | "
            f"العائد الفعلي ROAS: {stats.get('actual_roas', '0.00')}x"
        ),
        'top_product': top_prod,
        'top_content': 'بانتظار تسجيل بيانات تفاعل المحتوى',
        'top_campaign': '—',
        'customer_demand': f"عدد التعليقات المحللة: {nlp['summary']['total']}",
        'negative_signals': f"نسبة الاعتراضات: {nlp['summary']['negative_pct']}%",
        'opportunities': 'ربط طلبات المبيعات بالحملات النشطة لرفع دقة العائد ROAS',
    }
    colors = list({r['extracted_color'] for r in nlp['data'] if r.get('extracted_color')})
    prod_tags = list({r['extracted_product'] for r in nlp['data'] if r.get('extracted_product')})
    trends = {
        'rising_products': prod_tags, 'rising_colors': colors,
        'rising_sizes': [], 'rising_questions': [],
        'silent_audience_count': 0, 'lost_opportunities_count': 0,
    }
    return {'brief': brief, 'trends': trends}


def list_recommendations() -> list:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM marketing.ai_recommendations ORDER BY created_at DESC;")
        return [dict(r) for r in (cur.fetchall() or [])]


def approve_recommendation(rec_id: str) -> dict:
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("UPDATE marketing.ai_recommendations SET status = 'approved' WHERE rec_id = %s RETURNING *;", (rec_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError(f'Recommendation not found: {rec_id}')
        return dict(row)


def get_smart_alerts() -> list:
    alerts = []
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("SELECT campaign_name, actual_spend, budget FROM marketing.campaigns WHERE budget > 0 AND actual_spend > budget;")
        for r in (cur.fetchall() or []):
            alerts.append({'id': f"budget-{r['campaign_name']}", 'title': f"تجاوز ميزانية: {r['campaign_name']}", 'msg': f"الإنفاق ({r['actual_spend']}) تجاوز الميزانية ({r['budget']})."})
        cur.execute("SELECT COUNT(*) AS cnt FROM marketing.marketing_platforms WHERE status = 'connected';")
        if int((cur.fetchone() or {}).get('cnt') or 0) == 0:
            alerts.append({'id': 'no-platforms', 'title': 'وضع التشغيل اليدوي نشط', 'msg': 'لم يتم ربط منصة عبر OAuth بعد؛ يمكنك إدخال الحملات والمحتوى يدوياً ومتابعة المبيعات.'})
    return alerts


def get_customer_intelligence() -> dict:
    with get_marketing_cursor(commit=False) as cur:
        cur.execute("""
            SELECT conv.conversation_id AS id,
                   COALESCE(conv.customer_name_snapshot, 'عميل منصة') AS name,
                   COALESCE(conv.customer_phone_snapshot, '') AS phone,
                   COALESCE(ci.intent_score, 0) AS intent_score,
                   COALESCE(ci.intent_bracket, 'General') AS notes
            FROM marketing.conversations conv
            LEFT JOIN marketing.ai_conversation_intent ci ON conv.conversation_id = ci.conversation_id
            ORDER BY ci.intent_score DESC NULLS LAST, conv.last_message_at DESC
            LIMIT 60;
        """)
        rows = [dict(r) for r in (cur.fetchall() or [])]
    if not rows:
        return {}
    segs = {'hot_leads': [], 'warm_prospects': [], 'general_inquiries': []}
    for r in rows:
        sc = float(r.get('intent_score') or 0)
        if sc >= 70:
            segs['hot_leads'].append(r)
        elif sc >= 40:
            segs['warm_prospects'].append(r)
        else:
            segs['general_inquiries'].append(r)
    return {k: v for k, v in segs.items() if v}


def answer_ai_chat(question: str) -> dict:
    q = str(question or '').strip()
    stats = get_dashboard_stats()
    prods = get_products_intelligence()
    top = prods[0] if prods else None
    if 'موديل' in q or 'منتج' in q:
        ans = f"أفضل موديل حسب بيانات التسويق: {top['model_name']} (إيرادات: {top['revenue']}، طلبات: {top['orders']})" if top else 'لا توجد بيانات منتجات مرتبطة بحملات حتى الآن.'
    elif 'هدر' in q or 'ميزانية' in q:
        ans = f"إجمالي الإنفاق الحالي {stats.get('total_spend', '0')} مقابل عائد ROAS {stats.get('actual_roas', '0.00')}x عبر {stats.get('total_campaigns', 0)} حملات."
    else:
        ans = f"ملخص الأداء الحي: {stats.get('active_campaigns', 0)} حملات نشطة، {stats.get('total_attributed_orders', 0)} طلبات منسوبة، وإيرادات {stats.get('total_attributed_revenue', '0')}."
    return {'success': True, 'answer': ans, 'data_source': 'marketing.* (Live PostgreSQL)'}


def trigger_manual_sync() -> dict:
    with get_marketing_cursor(commit=True) as cur:
        cur.execute("UPDATE marketing.marketing_platforms SET last_sync = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP WHERE status = 'connected';")
    return {'success': True, 'message': 'تمت مزامنة المؤشرات وتحديث الطوابع الزمنية بنجاح', 'stats': get_dashboard_stats()}
