import logging
from .db_pool import get_db_cursor

logger = logging.getLogger("LittlePrincesses_PG_QualityDashboard")


def get_quality_dashboard_pg(params=None):
    total_orders, total_sales = 0, 0.0
    evaluations = []
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM quality_inspections ORDER BY created_at DESC;")
        inspections = cur.fetchall() or []
        for r in inspections:
            for k in ('created_at', 'updated_at', 'inspection_date'):
                if r.get(k): r[k] = str(r[k])
        cur.execute("SELECT * FROM quality_defects ORDER BY created_at DESC;")
        defects = cur.fetchall() or []
        for r in defects:
            for k in ('created_at', 'updated_at', 'defect_date', 'due_date', 'resolved_date'):
                if r.get(k): r[k] = str(r[k])
            for k in ('rework_cost', 'waste_cost', 'return_cost', 'total_cost'):
                if r.get(k) is not None: r[k] = float(r[k])
        cur.execute("SELECT * FROM quality_feedback ORDER BY created_at DESC;")
        feedback = cur.fetchall() or []
        cur.execute("SELECT * FROM quality_complaints ORDER BY created_at DESC;")
        complaints = cur.fetchall() or []
        cur.execute("SELECT * FROM quality_returns ORDER BY created_at DESC;")
        returns = cur.fetchall() or []
        cur.execute("SELECT * FROM quality_actions ORDER BY created_at DESC;")
        actions = cur.fetchall() or []
        cur.execute("SELECT * FROM quality_checkpoints ORDER BY created_at DESC;")
        checkpoints = cur.fetchall() or []
        cur.execute("SELECT * FROM quality_settings LIMIT 20;")
        settings = cur.fetchall() or []
        cur.execute("SELECT to_regclass('public.quality_evaluations') AS tbl;")
        if (cur.fetchone() or {}).get('tbl'):
            cur.execute("SELECT * FROM public.quality_evaluations ORDER BY created_at DESC;")
            evaluations = cur.fetchall() or []
            for r in evaluations:
                r['record_id'] = r.get('id')
                for k in ('created_at', 'updated_at', 'record_date'):
                    if r.get(k): r[k] = str(r[k])
                for k in ('score', 'max_score', 'percentage', 'cost'):
                    if r.get(k) is not None: r[k] = float(r[k])
        cur.execute("SELECT COUNT(*) as total_orders, COALESCE(SUM(total_amount), 0) as total_sales FROM orders;")
        ord_stats = cur.fetchone()
        if ord_stats:
            total_orders = ord_stats['total_orders'] or 0
            total_sales = float(ord_stats['total_sales'] or 0.0)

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
        csat = None
        nps = None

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
        'oqs': oqs,
        'prod_score': prod_score,
        'cust_score': cust_score,
        'supp_score': supp_score,
        'defect_rate': defect_rate,
        'first_pass_yield': first_pass_yield,
        'fpy': first_pass_yield,
        'csat': csat,
        'csat_percentage': round((csat / 5.0) * 100.0, 1) if csat is not None else None,
        'nps': nps,
        'copq': total_copq,
        'copq_total': total_copq,
        'copq_percentage': copq_pct,
        'rework_cost': round(rework_cost, 2),
        'waste_cost': round(waste_cost, 2),
        'return_cost': round(return_cost + defect_return_cost, 2),
        'replacement_cost': round(replacement_cost, 2),
        'compensation_cost': round(comp_cost, 2),
        'total_orders': total_orders,
        'total_inspections': total_inspections,
        'total_defects': total_defects,
        'total_feedback': total_fb,
        'total_complaints': len(complaints),
        'total_returns': len(returns),
        'total_actions': len(actions),
        'total_evaluations': len(evaluations),
        'inspections': inspections,
        'defects': defects,
        'feedback': feedback,
        'complaints': complaints,
        'returns': returns,
        'corrective_actions': actions,
        'checkpoints': checkpoints,
        'settings': settings,
        'evaluations': evaluations,
    }


def get_quality_summary(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT count(*) as total_inspections FROM quality_inspections;")
        tot_insp = cur.fetchone()['total_inspections']
        cur.execute("SELECT count(*) as total_defects FROM quality_defects;")
        tot_def = cur.fetchone()['total_defects']
        cur.execute("SELECT count(*) as total_feedback, COALESCE(avg(rating), 0.0) as avg_rating FROM quality_feedback;")
        fb_info = cur.fetchone()
    return {
        "totalInspections": tot_insp,
        "totalDefects": tot_def,
        "totalFeedback": fb_info['total_feedback'],
        "averageRating": float(fb_info['avg_rating']) if fb_info['total_feedback'] else None,
        "status": "Healthy",
    }
