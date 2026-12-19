# services/pg/pg_bi_inventory_forecast.py
# Wave BI1: Weighted Fabric/Garment Demand Forecast, Reorder Point, ABC/XYZ & Dead Stock (Decimal-Only)

from contextlib import nullcontext
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from db_client import get_db_cursor
from services.pg.decimal_math import DEC_0, DEC_4, to_dec

_W30 = Decimal("0.5000")
_W60 = Decimal("0.3000")
_W90 = Decimal("0.2000")
_D30 = Decimal("30.0000")
_D60 = Decimal("60.0000")
_D90 = Decimal("90.0000")
_HUNDRED = Decimal("100.0000")
_OUT_TYPES = ("out", "issue", "sale", "cut", "consume", "production", "dispatch", "pos")


def _is_outbound(tx_type: str, qty: Decimal) -> bool:
    if qty < DEC_0:
        return True
    low = str(tx_type or "").strip().lower()
    return any(k in low for k in _OUT_TYPES) and "return" not in low and "rto" not in low


def _xyz_class(r30: Decimal, r60: Decimal, r90: Decimal) -> str:
    mean = to_dec((r30 + r60 + r90) / Decimal(3))
    if mean <= DEC_0:
        return "Z"
    spread = max(r30, r60, r90) - min(r30, r60, r90)
    cv = to_dec(spread / mean)
    if cv <= Decimal("0.2500"):
        return "X"
    return "Y" if cv <= Decimal("0.6000") else "Z"


def get_inventory_forecast_report(tenant_id: str, params: dict | None = None, cur=None) -> dict:
    """Computes 30/60/90d weighted consumption, days of cover, reorder alerts, ABC/XYZ & dead stock."""
    p = params or {}
    as_of = date.fromisoformat(str(p["as_of_date"])) if p.get("as_of_date") else date.today()
    d30, d60, d90 = as_of - timedelta(days=30), as_of - timedelta(days=60), as_of - timedelta(days=90)
    dead_days_threshold = max(30, int(p.get("dead_stock_days") or 60))

    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        cur.execute(
            "SELECT COALESCE(MAX(demand_multiplier), 1.0000) AS mult "
            "FROM public.bi_seasonal_multipliers "
            "WHERE is_active = TRUE AND start_date <= %s::date AND end_date >= %s::date;",
            ((as_of + timedelta(days=21)).isoformat(), as_of.isoformat()),
        )
        season_mult = to_dec((cur.fetchone() or {}).get("mult")) or Decimal("1.0000")

        cur.execute(
            "SELECT id, item_code, name, category, item_type, unit, "
            "COALESCE(available_qty, quantity, 0) AS avail_qty, COALESCE(unit_cost, 0) AS unit_cost, "
            "COALESCE(min_limit, 0) AS min_limit, COALESCE(reorder_point, 0) AS cfg_rop, "
            "COALESCE(lead_time_days, 7) AS lead_days, COALESCE(safety_stock, 0) AS cfg_safety "
            "FROM public.inventory WHERE LOWER(COALESCE(status, 'active')) <> 'archived' ORDER BY id ASC;"
        )
        items = cur.fetchall() or []

        cur.execute(
            "SELECT inventory_id, transaction_type, quantity, COALESCE(transaction_date, created_at::date) AS tx_dt "
            "FROM public.inventory_transactions "
            "WHERE inventory_id IS NOT NULL AND COALESCE(transaction_date, created_at::date) >= %s::date "
            "AND COALESCE(transaction_date, created_at::date) <= %s::date;",
            (d90.isoformat(), as_of.isoformat()),
        )
        tx_rows = cur.fetchall() or []

    usage = {}
    for tx in tx_rows:
        iid = str(tx["inventory_id"])
        qty = to_dec(tx["quantity"])
        if not _is_outbound(tx["transaction_type"], qty):
            continue
        aq, dt = abs(qty), tx["tx_dt"]
        u = usage.setdefault(iid, {"q30": DEC_0, "q60": DEC_0, "q90": DEC_0, "last_dt": None})
        u["q90"] = to_dec(u["q90"] + aq)
        if dt >= d60:
            u["q60"] = to_dec(u["q60"] + aq)
        if dt >= d30:
            u["q30"] = to_dec(u["q30"] + aq)
        if u["last_dt"] is None or dt > u["last_dt"]:
            u["last_dt"] = dt

    enriched, tot_value = [], DEC_0
    for it in items:
        iid = str(it["id"])
        u = usage.get(iid, {"q30": DEC_0, "q60": DEC_0, "q90": DEC_0, "last_dt": None})
        r30, r60, r90 = to_dec(u["q30"] / _D30), to_dec(u["q60"] / _D60), to_dec(u["q90"] / _D90)
        daily = to_dec((r30 * _W30 + r60 * _W60 + r90 * _W90) * season_mult)
        avail, ucost = to_dec(it["avail_qty"]), to_dec(it["unit_cost"])
        lead = max(1, int(it["lead_days"] or 7))
        cfg_safety = to_dec(it["cfg_safety"])
        safety = cfg_safety if cfg_safety > DEC_0 else to_dec(daily * Decimal(3))
        rop = max(to_dec(daily * Decimal(lead) + safety), to_dec(it["cfg_rop"]), to_dec(it["min_limit"]))
        days_cover = to_dec(avail / daily) if daily > DEC_0 else Decimal("9999.0000")
        needs_reorder = (daily > DEC_0 and avail <= rop) or (rop > DEC_0 and avail <= rop)
        order_qty = to_dec(max(DEC_0, to_dec(rop + daily * _D30) - avail)) if needs_reorder else DEC_0
        if order_qty > DEC_0:
            order_qty = order_qty.to_integral_value(rounding=ROUND_CEILING).quantize(DEC_4)
        days_since = (as_of - u["last_dt"]).days if u["last_dt"] else 999
        is_dead = avail > DEC_0 and ((u["q60"] <= DEC_0 and days_since >= dead_days_threshold) or days_cover > Decimal(180))
        stock_val = to_dec(avail * ucost)
        annual_val = to_dec(max(u["q90"] * Decimal(4) * ucost, stock_val))
        tot_value = to_dec(tot_value + annual_val)
        enriched.append({
            "inventory_id": iid, "item_code": str(it["item_code"] or ""), "name": str(it["name"] or ""),
            "category": str(it["category"] or ""), "unit": str(it["unit"] or ""),
            "available_qty": avail, "stock_value": stock_val, "annual_value": annual_val,
            "weighted_daily_usage": daily, "days_of_cover": days_cover, "lead_time_days": lead,
            "safety_stock": safety, "reorder_point": rop, "suggested_order_qty": order_qty,
            "needs_reorder": needs_reorder, "is_dead_stock": is_dead, "xyz": _xyz_class(r30, r60, r90),
        })

    enriched.sort(key=lambda x: x["annual_value"], reverse=True)
    cum, rows_out, reorder_alerts, dead_count, frozen_capital = DEC_0, [], 0, 0, DEC_0
    for row in enriched:
        cum = to_dec(cum + row["annual_value"])
        share = to_dec((cum / tot_value) * _HUNDRED) if tot_value > DEC_0 else _HUNDRED
        abc = next((lbl for thr, lbl in ((Decimal(80), "A"), (Decimal(95), "B")) if share <= thr), "C")
        reorder_alerts += int(row["needs_reorder"])
        if row["is_dead_stock"]:
            dead_count += 1
            frozen_capital = to_dec(frozen_capital + row["stock_value"])
        rows_out.append({
            "inventory_id": row["inventory_id"], "item_code": row["item_code"], "name": row["name"],
            "category": row["category"], "unit": row["unit"],
            "available_qty": str(to_dec(row["available_qty"], DEC_4)),
            "weighted_daily_usage": str(to_dec(row["weighted_daily_usage"], DEC_4)),
            "days_of_cover": str(to_dec(row["days_of_cover"], DEC_4)),
            "lead_time_days": row["lead_time_days"],
            "safety_stock": str(to_dec(row["safety_stock"], DEC_4)),
            "reorder_point": str(to_dec(row["reorder_point"], DEC_4)),
            "suggested_order_qty": str(to_dec(row["suggested_order_qty"], DEC_4)),
            "needs_reorder": row["needs_reorder"], "is_dead_stock": row["is_dead_stock"],
            "stock_value": str(to_dec(row["stock_value"], DEC_4)), "abc_xyz": f"{abc}{row['xyz']}",
        })

    return {
        "as_of_date": as_of.isoformat(), "seasonal_multiplier": str(to_dec(season_mult, DEC_4)),
        "summary": {
            "total_items": len(rows_out), "reorder_alerts_count": reorder_alerts,
            "dead_stock_count": dead_count, "frozen_capital": str(to_dec(frozen_capital, DEC_4)),
        },
        "items": rows_out,
    }
