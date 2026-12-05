# services/pg/pg_quality_intelligence.py
# Real-time Quality Intelligence & Multi-Dimensional Analytics from PostgreSQL
# Architectural Standards: Strictly < 220 lines per file

import logging
from .db_pool import get_db_cursor, clean_str

logger = logging.getLogger("LittlePrincesses_PG_QualityIntelligence")


def get_quality_intelligence(dimension=None):
    """
    Computes real-time Quality Intelligence metrics and multi-dimensional breakdowns
    directly from live PostgreSQL tables (quality_inspections, quality_defects, quality_complaints).
    """
    dim = clean_str(dimension or 'summary').lower()

    with get_db_cursor(commit=False) as cur:
        if dim == 'defects':
            cur.execute("""
                SELECT COALESCE(defect_type, defect_category, 'عام') as defect_category,
                       COALESCE(severity, 'Medium') as severity,
                       COALESCE(production_stage, 'غير محدد') as stage,
                       COUNT(*) as total_count,
                       COALESCE(SUM(rework_cost), 0.0) as total_rework_cost,
                       COALESCE(SUM(waste_cost), 0.0) as total_waste_cost,
                       COALESCE(SUM(total_cost), 0.0) as total_cost
                FROM quality_defects
                GROUP BY defect_category, severity, stage
                ORDER BY total_count DESC;
            """)
            rows = [dict(r) for r in cur.fetchall() or []]
            for r in rows:
                for k in ('total_rework_cost', 'total_waste_cost', 'total_cost'):
                    r[k] = float(r[k])
            return {'dimension': 'defects', 'categories': rows, 'count': len(rows)}

        if dim in ('workers', 'tailors'):
            cur.execute("""
                SELECT COALESCE(
                           NULLIF(TRIM(po.tailor_name), ''),
                           NULLIF(TRIM(po.cutter_name), ''),
                           NULLIF(TRIM(po.embroiderer_name), ''),
                           NULLIF(TRIM(po.finisher_name), ''),
                           'غير معيّن'
                       ) as worker_name,
                       COUNT(*) as total_checked,
                       COALESCE(SUM(qi.quantity_passed), 0) as total_passed,
                       COALESCE(SUM(qi.quantity_failed), 0) as total_failed,
                       ROUND(COALESCE(AVG(CASE WHEN UPPER(qi.inspection_result) IN ('PASS', 'PASSED', 'ناجح') THEN 100.0 ELSE 0.0 END), 100.0), 1) as pass_rate
                FROM quality_inspections qi
                LEFT JOIN production_orders po ON po.id = qi.production_order_id
                GROUP BY worker_name
                ORDER BY pass_rate DESC, total_checked DESC;
            """)
            rows = [dict(r) for r in cur.fetchall() or []]
            for r in rows:
                r['pass_rate'] = float(r['pass_rate'])
            return {'dimension': 'workers', 'workers': rows, 'count': len(rows)}

        if dim in ('stages', 'production_stages'):
            cur.execute("""
                SELECT COALESCE(production_stage, 'مرحلة عامة') as stage_name,
                       COUNT(*) as total_inspections,
                       COALESCE(SUM(quantity_passed), 0) as total_passed,
                       COALESCE(SUM(quantity_failed), 0) as total_failed,
                       ROUND(COALESCE(AVG(CASE WHEN inspection_result IN ('PASS', 'PASSED', 'ناجح') THEN 100.0 ELSE 0.0 END), 100.0), 1) as fpy
                FROM quality_inspections
                GROUP BY stage_name
                ORDER BY total_inspections DESC;
            """)
            rows = [dict(r) for r in cur.fetchall() or []]
            for r in rows:
                r['fpy'] = float(r['fpy'])
            return {'dimension': 'stages', 'stages': rows, 'count': len(rows)}

        if dim in ('trends', 'timeline'):
            cur.execute("""
                SELECT TO_CHAR(inspection_date, 'YYYY-MM') as period,
                       COUNT(*) as total_inspections,
                       COALESCE(SUM(CASE WHEN inspection_result IN ('PASS', 'PASSED', 'ناجح') THEN 1 ELSE 0 END), 0) as passed,
                       COALESCE(SUM(CASE WHEN inspection_result NOT IN ('PASS', 'PASSED', 'ناجح') THEN 1 ELSE 0 END), 0) as failed
                FROM quality_inspections
                WHERE inspection_date IS NOT NULL
                GROUP BY period
                ORDER BY period ASC;
            """)
            rows = [dict(r) for r in cur.fetchall() or []]
            return {'dimension': 'trends', 'trends': rows, 'count': len(rows)}

        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM quality_inspections) AS total_inspections,
                (SELECT COALESCE(SUM(CASE WHEN inspection_result IN ('PASS', 'PASSED', 'ناجح') THEN 1 ELSE 0 END), 0) FROM quality_inspections) AS passed_count,
                (SELECT COALESCE(SUM(CASE WHEN inspection_result NOT IN ('PASS', 'PASSED', 'ناجح') THEN 1 ELSE 0 END), 0) FROM quality_inspections) AS failed_count,
                (SELECT COUNT(*) FROM quality_defects) AS total_defects,
                (SELECT COALESCE(SUM(total_cost), 0.0) FROM quality_defects) AS def_copq,
                (SELECT COALESCE(SUM(COALESCE(refund_amount, 0.0) + COALESCE(replacement_cost, 0.0)), 0.0) FROM quality_returns) AS ret_copq,
                (SELECT COUNT(*) FROM quality_complaints) AS total_complaints,
                (SELECT COALESCE(SUM(compensation_cost), 0.0) FROM quality_complaints) AS cmp_copq,
                (SELECT COUNT(*) FROM quality_actions) AS total_actions,
                (SELECT COALESCE(SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END), 0) FROM quality_actions) AS completed_actions,
                COALESCE((
                    SELECT json_agg(t) FROM (
                        SELECT COALESCE(defect_type, 'عيب عام') as name, COUNT(*) as count
                        FROM quality_defects GROUP BY name ORDER BY count DESC LIMIT 5
                    ) t
                ), '[]'::json) AS top_defects;
        """)
        s = dict(cur.fetchone() or {})
        tot_insp = int(s.get('total_inspections') or 0)
        passed_insp = int(s.get('passed_count') or 0)
        fpy = round((passed_insp / max(1, tot_insp)) * 100.0, 1) if tot_insp > 0 else 100.0
        tot_coq = round(float(s.get('def_copq') or 0.0) + float(s.get('ret_copq') or 0.0) + float(s.get('cmp_copq') or 0.0), 2)

        return {
            'dimension': 'summary',
            'first_pass_yield': fpy,
            'fpy_label': f"{fpy}%",
            'total_inspections': tot_insp,
            'passed_inspections': passed_insp,
            'failed_inspections': int(s.get('failed_count') or 0),
            'total_defects': int(s.get('total_defects') or 0),
            'cost_of_quality': tot_coq,
            'total_complaints': int(s.get('total_complaints') or 0),
            'capa_actions_total': int(s.get('total_actions') or 0),
            'capa_actions_completed': int(s.get('completed_actions') or 0),
            'top_defects': list(s.get('top_defects') or []),
            'quality_health': 'EXCELLENT' if fpy >= 95.0 else ('GOOD' if fpy >= 85.0 else 'ATTENTION_REQUIRED')
        }
