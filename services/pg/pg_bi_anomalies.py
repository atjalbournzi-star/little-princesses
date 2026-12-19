# services/pg/pg_bi_anomalies.py
# Wave BI1: Deterministic Financial Anomaly Radar, Executive Cockpit Summary & Safe CSV Export (<= 200 L)

import csv
import io
import json
from contextlib import nullcontext
from datetime import date, timedelta
from decimal import Decimal

from db_client import get_db_cursor
from services.pg.decimal_math import DEC_0, DEC_4, to_dec
from services.pg.pg_bi_capacity import (
    calculate_promised_delivery_date,
    get_atelier_capacity_snapshot,
)
from services.pg.pg_bi_inventory_forecast import get_inventory_forecast_report
from services.pg.pg_bi_profitability import get_unit_economics_report
from services.security.input_validator import sanitize_spreadsheet_row

_HUNDRED = Decimal("100.0000")


def _build_alert(fp: str, atype: str, sev: str, etype: str, eid: str, mval: Decimal, bval: Decimal, title: str, details: dict) -> dict:
    dev = to_dec(((mval - bval) / bval) * _HUNDRED) if bval > DEC_0 else _HUNDRED
    return {
        "fingerprint": fp[:96], "anomaly_type": atype, "severity": sev, "entity_type": etype,
        "entity_id": str(eid)[:64], "metric_value": to_dec(mval), "baseline_value": to_dec(bval),
        "deviation_pct": to_dec(dev), "title_ar": title[:180], "details": details,
    }


def _scan_rules(cur, since_date: date) -> list[dict]:
    alerts: list[dict] = []
    cur.execute(
        "SELECT id, order_no, COALESCE(created_by, 'unknown') AS staff, "
        "COALESCE(subtotal, 0) AS sub, COALESCE(discount, 0) AS disc "
        "FROM public.orders WHERE order_date >= %s::date AND COALESCE(subtotal, 0) > 0;",
        (since_date.isoformat(),),
    )
    ords = cur.fetchall() or []
    pcts = [to_dec((to_dec(r["disc"]) / to_dec(r["sub"])) * _HUNDRED) for r in ords]
    base_disc = to_dec(sum(pcts, DEC_0) / Decimal(len(pcts))) if pcts else DEC_0
    for r, pct in zip(ords, pcts, strict=True):
        if pct >= Decimal(25) or (pct >= Decimal(15) and (base_disc == DEC_0 or pct >= to_dec(base_disc * Decimal("1.5")))):
            alerts.append(_build_alert(
                f"disc:{r['id']}", "EXCEPTIONAL_DISCOUNT", "HIGH" if pct >= Decimal(25) else "MEDIUM",
                "order", r["id"], pct, base_disc,
                f"خصم استثنائي {pct:.2f}% على الطلب {r['order_no']} بواسطة {r['staff']}",
                {"order_no": r["order_no"], "staff": r["staff"]},
            ))

    cur.execute(
        "SELECT id, production_order_id, COALESCE(scrap_qty, 0) AS sq, "
        "COALESCE(allowable_scrap_qty, 0) AS aq, COALESCE(abnormal_scrap_cost, 0) AS ac "
        "FROM public.production_variance_logs WHERE created_at::date >= %s::date;",
        (since_date.isoformat(),),
    )
    for r in cur.fetchall() or []:
        sq, aq, ac = to_dec(r["sq"]), to_dec(r["aq"]), to_dec(r["ac"])
        if ac > DEC_0 or (aq > DEC_0 and sq > to_dec(aq * Decimal("1.5"))):
            alerts.append(_build_alert(
                f"scrap:{r['id']}", "ABNORMAL_SCRAP_SPIKE", "HIGH", "production_order",
                r["production_order_id"], sq, aq,
                f"ارتفاع غير طبيعي في هالك القماش لأمر الإنتاج {r['production_order_id']}",
                {"abnormal_scrap_cost": str(to_dec(ac, DEC_4))},
            ))

    cur.execute(
        "SELECT COALESCE(NULLIF(oi.age_size,''), 'STANDARD') AS sz, COUNT(*) AS tot, "
        "SUM(CASE WHEN LOWER(COALESCE(o.status,'')) IN ('returned','refunded','cancelled','canceled') THEN 1 ELSE 0 END) AS rets "
        "FROM public.order_items oi JOIN public.orders o ON o.id = oi.order_id "
        "WHERE o.order_date >= %s::date GROUP BY 1 HAVING COUNT(*) >= 2;",
        (since_date.isoformat(),),
    )
    for r in cur.fetchall() or []:
        rate = to_dec((Decimal(r["rets"]) / Decimal(r["tot"])) * _HUNDRED)
        if int(r["rets"]) >= 2 and rate >= Decimal("25.0000"):
            alerts.append(_build_alert(
                f"ret_size:{r['sz']}:{since_date.isoformat()}", "SIZE_RETURN_SPIKE", "HIGH", "age_size",
                r["sz"], rate, Decimal("10.0000"),
                f"ارتفاع مرتجعات المقاس ({r['sz']}) إلى {rate:.2f}%",
                {"returns": int(r["rets"]), "total": int(r["tot"])},
            ))

    cur.execute(
        "SELECT c.id, c.name, COALESCE(SUM(o.remaining_amount), 0) AS overdue, COALESCE(c.credit_limit, 0) AS clim "
        "FROM public.orders o JOIN public.customers c ON c.id = o.customer_id "
        "WHERE COALESCE(o.remaining_amount, 0) > 0 AND COALESCE(o.due_date, o.order_date) < %s::date "
        "GROUP BY c.id, c.name, c.credit_limit;",
        ((date.today() - timedelta(days=14)).isoformat(),),
    )
    for r in cur.fetchall() or []:
        ov = to_dec(r["overdue"])
        alerts.append(_build_alert(
            f"ar_slow:{r['id']}:{date.today().strftime('%Y-%m')}", "AR_COLLECTION_SLOWDOWN", "MEDIUM",
            "customer", r["id"], ov, to_dec(r["clim"]),
            f"تباطؤ تحصيل ذمم العميل {r['name']} بقيمة متأخرة {ov:.2f}", {"customer_name": r["name"]},
        ))

    cur.execute(
        "SELECT id, expense_no, COALESCE(category, 'GENERAL') AS cat, COALESCE(base_amount, amount, 0) AS amt "
        "FROM public.expenses WHERE date >= %s::date AND LOWER(COALESCE(status,'posted')) <> 'cancelled';",
        (since_date.isoformat(),),
    )
    exps = cur.fetchall() or []
    cat_sums: dict[str, list[Decimal]] = {}
    for e in exps:
        cat_sums.setdefault(str(e["cat"]), []).append(to_dec(e["amt"]))
    for e in exps:
        vals = cat_sums[str(e["cat"])]
        if len(vals) >= 2:
            avg, amt = to_dec(sum(vals, DEC_0) / Decimal(len(vals))), to_dec(e["amt"])
            if avg > DEC_0 and amt >= to_dec(avg * Decimal("1.75")):
                alerts.append(_build_alert(
                    f"exp_jump:{e['id']}", "VARIABLE_EXPENSE_JUMP", "MEDIUM", "expense",
                    e["id"], amt, avg, f"قفزة في مصروف ({e['cat']}) رقم {e['expense_no']}", {"category": e["cat"]},
                ))
    return alerts


def run_financial_anomaly_scan(tenant_id: str, persist: bool = True, lookback_days: int = 30, cur=None) -> dict:
    """Runs deterministic statistical anomaly rules and idempotently persists alerts."""
    since_d = date.today() - timedelta(days=max(7, min(365, int(lookback_days or 30))))
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=persist)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        detected = _scan_rules(cur, since_d)
        if persist:
            for a in detected:
                cur.execute(
                    "INSERT INTO public.bi_anomaly_alerts "
                    "(tenant_id, fingerprint, anomaly_type, severity, entity_type, entity_id, "
                    "metric_value, baseline_value, deviation_pct, title_ar, details_json) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb) "
                    "ON CONFLICT (tenant_id, fingerprint) DO UPDATE SET "
                    "metric_value = EXCLUDED.metric_value, deviation_pct = EXCLUDED.deviation_pct, "
                    "title_ar = EXCLUDED.title_ar, detected_at = CURRENT_TIMESTAMP;",
                    (
                        tenant_id, a["fingerprint"], a["anomaly_type"], a["severity"], a["entity_type"],
                        a["entity_id"], a["metric_value"], a["baseline_value"], a["deviation_pct"],
                        a["title_ar"], json.dumps(a["details"], ensure_ascii=False),
                    ),
                )
    out = [{**a, "metric_value": str(to_dec(a["metric_value"], DEC_4)), "baseline_value": str(to_dec(a["baseline_value"], DEC_4)), "deviation_pct": str(to_dec(a["deviation_pct"], DEC_4))} for a in detected]
    return {"lookback_days": int(lookback_days), "detected_count": len(out), "alerts": out}


def list_anomaly_alerts(tenant_id: str, status: str = "OPEN", cur=None) -> list[dict]:
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        cur.execute(
            "SELECT id, anomaly_type, severity, entity_type, entity_id, metric_value, baseline_value, "
            "deviation_pct, title_ar, status, detected_at FROM public.bi_anomaly_alerts "
            "WHERE (%s = 'ALL' OR status = %s) ORDER BY detected_at DESC LIMIT 100;",
            (status, status),
        )
        return [{**dict(r), "metric_value": str(to_dec(r["metric_value"], DEC_4)), "baseline_value": str(to_dec(r["baseline_value"], DEC_4)), "deviation_pct": str(to_dec(r["deviation_pct"], DEC_4)), "detected_at": r["detected_at"].isoformat() if r["detected_at"] else None} for r in (cur.fetchall() or [])]


def get_executive_cockpit_summary(tenant_id: str, params: dict | None = None, cur=None) -> dict:
    """Aggregates the 4 vital owner KPIs: True Profit, Liquidity vs Obligations, Capacity & Alerts."""
    prof = get_unit_economics_report(tenant_id, params, cur=cur)
    cap = get_atelier_capacity_snapshot(tenant_id, horizon_days=14, cur=cur)
    promise = calculate_promised_delivery_date(tenant_id, {"quantity": 1, "is_bespoke": True}, cur=cur)
    inv = get_inventory_forecast_report(tenant_id, params, cur=cur)
    anoms = list_anomaly_alerts(tenant_id, status="OPEN", cur=cur)

    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        cur.execute(
            "SELECT COALESCE(SUM(CASE WHEN account_code LIKE '101%%' OR account_code LIKE '102%%' THEN current_balance ELSE 0 END), 0) AS cash_bank, "
            "COALESCE(SUM(CASE WHEN account_code IN ('201','203','204','205','206') THEN ABS(current_balance) ELSE 0 END), 0) AS oblig "
            "FROM public.chart_of_accounts WHERE is_group = FALSE OR is_group IS NULL;"
        )
        fin = cur.fetchone() or {}
        cur.execute("SELECT COALESCE(SUM(cod_amount), 0) AS cod_pending FROM public.shipments WHERE is_cod = TRUE AND settled_at IS NULL AND status IN ('DELIVERED','COD_COLLECTED');")
        cod_pend = to_dec((cur.fetchone() or {}).get("cod_pending"))

    avail_liq = to_dec(to_dec(fin.get("cash_bank")) + cod_pend)
    oblig = to_dec(fin.get("oblig"))
    liq_ratio = to_dec(avail_liq / oblig) if oblig > DEC_0 else Decimal("99.0000")
    return {
        "profitability": {**prof["totals"], "gl_unexplained_diff": prof["gl_reconciliation"]["unexplained_diff"], "is_reconciled": prof["gl_reconciliation"]["is_reconciled"]},
        "liquidity": {"available_liquidity": str(avail_liq), "cod_pending": str(cod_pend), "upcoming_obligations": str(oblig), "coverage_ratio": str(liq_ratio)},
        "capacity": {"utilization_pct": cap["utilization_pct"], "capacity_status": cap["capacity_status"], "bottleneck_stage": cap["bottleneck_stage"], "next_promised_date": promise["promised_date"]},
        "alerts": {**inv["summary"], "open_anomalies_count": len(anoms)},
    }


def export_executive_csv(tenant_id: str, section: str = "profitability", params: dict | None = None, cur=None) -> str:
    """Exports BI tables as Formula-Injection-safe CSV using SSOT sanitize_spreadsheet_row."""
    sec = str(section or "profitability").strip().lower()
    section_map = {
        "inventory": lambda: get_inventory_forecast_report(tenant_id, params, cur=cur)["items"],
        "anomalies": lambda: list_anomaly_alerts(tenant_id, status="ALL", cur=cur),
        "capacity": lambda: get_atelier_capacity_snapshot(tenant_id, cur=cur)["stages"],
    }
    rows = section_map.get(sec, lambda: get_unit_economics_report(tenant_id, params, cur=cur)["rows"])()
    if not rows:
        return "status\nEMPTY\n"
    buf = io.StringIO()
    headers = list(rows[0].keys())
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(sanitize_spreadsheet_row(headers))
    for r in rows:
        writer.writerow(sanitize_spreadsheet_row([r.get(h, "") for h in headers]))
    return buf.getvalue()
