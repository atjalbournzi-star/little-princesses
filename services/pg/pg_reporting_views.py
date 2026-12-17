# services/pg/pg_reporting_views.py
# Wave SCALE1: Analytical Materialized Views Refresh (Autocommit + Advisory Lock) & Retention Ops
# Architectural Standards: Strictly <= 220 lines, zero float, Decimal-only financial values

import logging
from decimal import Decimal

from db_client import get_db_connection, get_db_cursor
from services.pg.pg_read_isolation import reporting_read_cursor

logger = logging.getLogger("LittlePrincesses_ReportingViews")

MANAGED_MVS = (
    "mv_scale1_daily_sales_kpi",
    "mv_scale1_monthly_gl_summary",
    "mv_scale1_inventory_snapshot",
)
_MV_LOCK_KEY_BASE = 884100


def _dec_str(val) -> str:
    if val is None:
        return "0.0000"
    return f"{Decimal(str(val)):.4f}"


def refresh_reporting_views(views: list[str] | tuple[str, ...] | None = None, concurrently: bool = True) -> dict:
    """Refresh managed analytical materialized views outside transaction blocks with advisory locks."""
    targets = tuple(v for v in (views or MANAGED_MVS) if v in MANAGED_MVS)
    if not targets:
        raise ValueError(f"No valid materialized views selected. Allowed: {MANAGED_MVS}")

    results = {}
    with get_db_connection() as conn:
        prev_autocommit = conn.autocommit
        try:
            if not prev_autocommit:
                conn.rollback()
            conn.autocommit = True
            with conn.cursor() as cur:
                for idx, mv_name in enumerate(targets, 1):
                    lock_key = _MV_LOCK_KEY_BASE + idx
                    cur.execute("SELECT pg_try_advisory_lock(%s);", (lock_key,))
                    got_lock = bool(cur.fetchone()[0])
                    if not got_lock:
                        results[mv_name] = "skipped_locked"
                        continue
                    try:
                        mode_sql = "CONCURRENTLY " if concurrently else ""
                        cur.execute(f"REFRESH MATERIALIZED VIEW {mode_sql}public.{mv_name};")
                        results[mv_name] = "refreshed"
                    finally:
                        cur.execute("SELECT pg_advisory_unlock(%s);", (lock_key,))
        finally:
            conn.autocommit = prev_autocommit
    return {"status": "ok", "concurrently": bool(concurrently), "views": results}


def fetch_daily_sales_kpi(start_date: str | None = None, end_date: str | None = None, tenant_id: str | None = None) -> list[dict]:
    clauses, params = [], []
    if start_date:
        clauses.append("order_date >= %s::date")
        params.append(start_date)
    if end_date:
        clauses.append("order_date <= %s::date")
        params.append(end_date)
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = (
        "SELECT order_date, order_count, gross_sales_base, gross_total_orig, paid_total_orig, refreshed_at "
        f"FROM public.v_scale1_daily_sales_kpi {where_sql} ORDER BY order_date DESC LIMIT 366;"
    )
    with reporting_read_cursor(tenant_id=tenant_id) as cur:
        cur.execute(sql, tuple(params))
        rows = cur.fetchall() or []
    return [
        {
            "order_date": str(r["order_date"]),
            "order_count": int(r["order_count"] or 0),
            "gross_sales_base": _dec_str(r["gross_sales_base"]),
            "gross_total_orig": _dec_str(r["gross_total_orig"]),
            "paid_total_orig": _dec_str(r["paid_total_orig"]),
            "refreshed_at": str(r["refreshed_at"]) if r.get("refreshed_at") else None,
        }
        for r in rows
    ]


def fetch_monthly_gl_summary(period_month: str | None = None, tenant_id: str | None = None) -> list[dict]:
    where_sql = "WHERE period_month = date_trunc('month', %s::date)::date" if period_month else ""
    params = (period_month,) if period_month else ()
    sql = (
        "SELECT period_month, account_id, line_count, total_debit_base, total_credit_base, net_base, refreshed_at "
        f"FROM public.v_scale1_monthly_gl_summary {where_sql} ORDER BY period_month DESC, account_id ASC LIMIT 1000;"
    )
    with reporting_read_cursor(tenant_id=tenant_id) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall() or []
    return [
        {
            "period_month": str(r["period_month"]),
            "account_id": str(r["account_id"]),
            "line_count": int(r["line_count"] or 0),
            "total_debit_base": _dec_str(r["total_debit_base"]),
            "total_credit_base": _dec_str(r["total_credit_base"]),
            "net_base": _dec_str(r["net_base"]),
            "refreshed_at": str(r["refreshed_at"]) if r.get("refreshed_at") else None,
        }
        for r in rows
    ]


def fetch_inventory_snapshot(tenant_id: str | None = None) -> list[dict]:
    sql = (
        "SELECT warehouse_id, sku_count, total_qty, reserved_qty, estimated_value_base, refreshed_at "
        "FROM public.v_scale1_inventory_snapshot ORDER BY warehouse_id ASC;"
    )
    with reporting_read_cursor(tenant_id=tenant_id) as cur:
        cur.execute(sql)
        rows = cur.fetchall() or []
    return [
        {
            "warehouse_id": str(r["warehouse_id"]),
            "sku_count": int(r["sku_count"] or 0),
            "total_qty": _dec_str(r["total_qty"]),
            "reserved_qty": _dec_str(r["reserved_qty"]),
            "estimated_value_base": _dec_str(r["estimated_value_base"]),
            "refreshed_at": str(r["refreshed_at"]) if r.get("refreshed_at") else None,
        }
        for r in rows
    ]


def ensure_future_partitions(months_ahead: int = 3) -> int:
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("SELECT public.fn_ensure_retention_partitions(%s) AS created;", (int(months_ahead),))
        row = cur.fetchone() or {}
        return int(row.get("created") or 0)


def run_retention_batch(
    tenant_id: str,
    target_table: str,
    batch_size: int = 500,
    retention_days: int = 90,
    dry_run: bool = False,
) -> dict:
    with get_db_cursor(commit=not dry_run, system_bypass=True) as cur:
        cur.execute(
            "SELECT archived_count, deleted_count, target_name, dry_run "
            "FROM public.fn_run_retention_maintenance(%s, %s, %s, %s, %s);",
            (tenant_id, target_table, int(batch_size), int(retention_days), bool(dry_run)),
        )
        row = dict(cur.fetchone() or {})
        return {
            "archived_count": int(row.get("archived_count") or 0),
            "deleted_count": int(row.get("deleted_count") or 0),
            "target_name": str(row.get("target_name") or target_table),
            "dry_run": bool(row.get("dry_run")),
        }
