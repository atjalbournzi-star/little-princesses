# services/pg/pg_mfg_bom_reports.py
# Standard vs Actual Material Yield & IAS 2 Manufacturing Variance Report (<= 220 lines, Static SQL)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec

DEC_100 = Decimal("100.0000")


def get_production_variance_report(params=None, cur=None):
    """Returns Standard vs Actual Yield & Variance Report per production order."""
    p = params or {}
    po_ref = clean_str(p.get("production_order_id") or p.get("po_id") or "") or None
    prod_id = clean_str(p.get("product_id") or "") or None

    def _run(c):
        c.execute(
            "SELECT v.id, v.production_order_id, po.production_order_no, po.product_id, po.product_name, "
            "v.inventory_id, iv.name AS material_name, v.pieces_count, v.unit_cost, v.standard_qty, "
            "v.allowable_scrap_qty, v.actual_qty, v.scrap_qty, v.normal_scrap_cost, v.abnormal_scrap_cost, "
            "v.material_usage_variance, v.expensed_variance_cost, v.journal_entry_id, v.status, v.created_at "
            "FROM public.production_variance_logs v "
            "JOIN public.production_orders po ON po.id = v.production_order_id "
            "LEFT JOIN public.inventory iv ON iv.id = v.inventory_id "
            "WHERE (%s::text IS NULL OR v.production_order_id = %s OR po.production_order_no = %s) "
            "AND (%s::text IS NULL OR po.product_id = %s) "
            "ORDER BY v.created_at DESC, v.id ASC;",
            (po_ref, po_ref, po_ref, prod_id, prod_id),
        )
        rows, tot_norm, tot_abn, tot_uvar, tot_exp = [], DEC_0, DEC_0, DEC_0, DEC_0
        for r in (c.fetchall() or []):
            aq, sq = to_dec(r["actual_qty"]), to_dec(r["scrap_qty"])
            yld = to_dec(((aq - sq) / aq) * DEC_100) if aq > DEC_0 else DEC_0
            nc = to_dec(r["normal_scrap_cost"])
            ac = to_dec(r["abnormal_scrap_cost"])
            uv = to_dec(r["material_usage_variance"])
            ex = to_dec(r["expensed_variance_cost"])
            tot_norm, tot_abn = to_dec(tot_norm + nc), to_dec(tot_abn + ac)
            tot_uvar, tot_exp = to_dec(tot_uvar + uv), to_dec(tot_exp + ex)
            rows.append({
                **dict(r), "unit_cost": float(to_dec(r["unit_cost"])),
                "standard_qty": float(to_dec(r["standard_qty"])),
                "allowable_scrap_qty": float(to_dec(r["allowable_scrap_qty"])),
                "actual_qty": float(aq), "scrap_qty": float(sq), "yield_pct": float(yld),
                "normal_scrap_cost": float(nc), "abnormal_scrap_cost": float(ac),
                "material_usage_variance": float(uv), "expensed_variance_cost": float(ex),
                "created_at": str(r["created_at"]) if r.get("created_at") else None,
            })
        return {
            "rows": rows, "count": len(rows),
            "summary": {
                "total_normal_scrap_capitalized": float(tot_norm),
                "total_abnormal_scrap_cost": float(tot_abn),
                "total_material_usage_variance": float(tot_uvar),
                "total_expensed_variance": float(tot_exp),
            },
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)
