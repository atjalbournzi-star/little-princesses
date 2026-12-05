import logging
from .db_pool import get_db_cursor

logger = logging.getLogger("LittlePrincesses_PG_QualityDashboard")


def get_quality_dashboard_pg(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_inspections ORDER BY created_at DESC) t), '[]'::json) AS inspections,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_defects ORDER BY created_at DESC) t), '[]'::json) AS defects,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_feedback ORDER BY created_at DESC) t), '[]'::json) AS feedback,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_complaints ORDER BY created_at DESC) t), '[]'::json) AS complaints,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_returns ORDER BY created_at DESC) t), '[]'::json) AS returns,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_actions ORDER BY created_at DESC) t), '[]'::json) AS actions,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_checkpoints ORDER BY created_at DESC) t), '[]'::json) AS checkpoints,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM quality_settings LIMIT 20) t), '[]'::json) AS settings,
                COALESCE((SELECT json_agg(t) FROM (SELECT * FROM public.quality_evaluations ORDER BY created_at DESC) t), '[]'::json) AS evaluations,
                (SELECT COUNT(*) FROM orders) AS total_orders,
                (SELECT COALESCE(SUM(total_amount), 0) FROM orders) AS total_sales;
        """)
        payload = cur.fetchone() or {}

    inspections = list(payload.get('inspections') or [])
    for r in inspections:
        for k in ('created_at', 'updated_at', 'inspection_date'):
            if r.get(k): r[k] = str(r[k])
    defects = list(payload.get('defects') or [])
    for r in defects:
        for k in ('created_at', 'updated_at', 'defect_date', 'due_date', 'resolved_date'):
            if r.get(k): r[k] = str(r[k])
        for k in ('rework_cost', 'waste_cost', 'return_cost', 'total_cost'):
            if r.get(k) is not None: r[k] = float(r[k])
    feedback = list(payload.get('feedback') or [])
    complaints = list(payload.get('complaints') or [])
    returns = list(payload.get('returns') or [])
    actions = list(payload.get('actions') or [])
    checkpoints = list(payload.get('checkpoints') or [])
    settings = list(payload.get('settings') or [])
    evaluations = list(payload.get('evaluations') or [])
    for r in evaluations:
        r['record_id'] = r.get('id')
        for k in ('created_at', 'updated_at', 'record_date'):
            if r.get(k): r[k] = str(r[k])
        for k in ('score', 'max_score', 'percentage', 'cost'):
            if r.get(k) is not None: r[k] = float(r[k])

    total_orders = int(payload.get('total_orders') or 0)
    total_sales = float(payload.get('total_sales') or 0.0)
    total_inspections = len(inspections)
    passed_inspections = sum(1 for i in inspections if str(i.get('inspection_result', '')).upper() in ('PASS', 'PASSED', 'ناجح'))
    first_pass_yield = round((passed_inspections / total_inspections * 100), 1) if total_inspections > 0 else None

    total_defects = len(defects)
    defect_rate = round((total_defects / total_inspections * 100), 1) if total_inspections > 0 else None

    total_fb = len(feedback)
    if total_fb > 0:
        ratings = [float(f.get('rating') or 5.0) for f in feedback]
        csat = round(sum(ratings) / total_fb, 1)
        promoters = sum(1 for r in ratings if r >= 5.0)
        detractors = sum(1 for r in ratings if r <= 3.0)
        nps = round(((promoters - detractors) / total_fb) * 100)
    else:
        csat, nps = None, None

    rework_cost = sum(float(d.get('rework_cost') or 0.0) for d in defects)
    waste_cost = sum(float(d.get('waste_cost') or 0.0) for d in defects)
    defect_return_cost = sum(float(d.get('return_cost') or 0.0) for d in defects)
    return_cost = sum(float(r.get('refund_amount') or 0.0) for r in returns)
    replacement_cost = sum(float(r.get('replacement_cost') or 0.0) for r in returns)
    comp_cost = sum(float(c.get('compensation_cost') or 0.0) for c in complaints)
    total_copq = round(rework_cost + waste_cost + defect_return_cost + return_cost + replacement_cost + comp_cost, 2)
    copq_pct = round((total_copq / total_sales * 100), 1) if total_sales > 0 else 0.0

    supp_insp = [i for i in inspections if any(k in str(i.get('production_stage') or '').lower() for k in ('supplier', 'incoming', 'خامات', 'توريد'))]
    supp_evals = [e for e in evaluations if any(k in str(e.get('entity_type') or e.get('evaluation_type') or '').lower() for k in ('supplier', 'مورد'))]
    supp_total = len(supp_insp) + len(supp_evals)
    supp_score = None
    if supp_total > 0:
        s_pass = sum(1 for i in supp_insp if str(i.get('inspection_result', '')).upper() in ('PASS', 'PASSED', 'ناجح'))
        s_eval = sum(float(e.get('percentage') or 0.0) for e in supp_evals)
        supp_score = round(((s_pass * 100.0) + s_eval) / supp_total, 1)

    prod_score = max(50.0, min(100.0, round(100.0 - (defect_rate * 3.0), 1))) if defect_rate is not None else None
    cust_score = max(50.0, min(100.0, round((csat / 5.0) * 100.0, 1))) if csat is not None else None
    active_parts = [(v, w) for v, w in ((prod_score, 0.45), (cust_score, 0.35), (supp_score, 0.20)) if v is not None]
    oqs = round(sum(v * w for v, w in active_parts) / sum(w for _, w in active_parts), 1) if active_parts else None

    return {
        'oqs': oqs, 'prod_score': prod_score, 'cust_score': cust_score, 'supp_score': supp_score,
        'defect_rate': defect_rate, 'first_pass_yield': first_pass_yield, 'fpy': first_pass_yield,
        'csat': csat, 'csat_percentage': round((csat / 5.0) * 100.0, 1) if csat is not None else None,
        'nps': nps, 'copq': total_copq, 'copq_total': total_copq, 'copq_percentage': copq_pct,
        'rework_cost': round(rework_cost, 2), 'waste_cost': round(waste_cost, 2),
        'return_cost': round(return_cost + defect_return_cost, 2),
        'replacement_cost': round(replacement_cost, 2), 'compensation_cost': round(comp_cost, 2),
        'total_orders': total_orders, 'total_inspections': total_inspections,
        'total_defects': total_defects, 'total_feedback': total_fb,
        'total_complaints': len(complaints), 'total_returns': len(returns),
        'total_actions': len(actions), 'total_evaluations': len(evaluations),
        'inspections': inspections, 'defects': defects, 'feedback': feedback,
        'complaints': complaints, 'returns': returns, 'corrective_actions': actions,
        'checkpoints': checkpoints, 'settings': settings, 'evaluations': evaluations,
    }


def get_quality_summary(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT
                (SELECT count(*) FROM quality_inspections) AS total_inspections,
                (SELECT count(*) FROM quality_defects) AS total_defects,
                (SELECT count(*) FROM quality_feedback) AS total_feedback,
                (SELECT COALESCE(avg(rating), 0.0) FROM quality_feedback) AS avg_rating;
        """)
        row = cur.fetchone() or {}
    tot_fb = int(row.get('total_feedback') or 0)
    return {
        "totalInspections": int(row.get('total_inspections') or 0),
        "totalDefects": int(row.get('total_defects') or 0),
        "totalFeedback": tot_fb,
        "averageRating": float(row.get('avg_rating') or 0.0) if tot_fb else None,
        "status": "Healthy",
    }
