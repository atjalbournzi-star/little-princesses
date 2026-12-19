# services/pg/pg_bi_capacity.py
# Wave BI1: Atelier Capacity Planning, Bottleneck Radar & Promised Delivery Date Engine (Decimal-Only)

from contextlib import nullcontext
from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal

from db_client import get_db_cursor
from services.pg.decimal_math import DEC_0, DEC_4, to_dec

STAGES = ("cutting", "sewing", "embroidery", "finishing", "packaging")
_DEFAULT_STD_MINS = {"cutting": 35, "sewing": 120, "embroidery": 60, "finishing": 30, "packaging": 15}
_ROLE_STAGE_MAP = {
    "cutter": "cutting", "قص": "cutting",
    "tailor": "sewing", "خياط": "sewing", "seamstress": "sewing",
    "embroider": "embroidery", "تطريز": "embroidery",
    "finish": "finishing", "iron": "finishing", "كوي": "finishing", "qc": "finishing", "فحص": "finishing",
    "packag": "packaging", "تغليف": "packaging",
}
_CLOSED_STATUSES = frozenset({"completed", "delivered", "cancelled", "canceled"})
_HUNDRED = Decimal("100.0000")
_ONE = Decimal("1.0000")


def _map_stage(raw_text: str) -> str:
    low = str(raw_text or "").strip().lower()
    for token, stg in _ROLE_STAGE_MAP.items():
        if token in low:
            return stg
    return "sewing"


def _add_working_days(start: date, working_days: int, off_weekday: int = 4) -> date:
    cur_d = start
    rem = max(0, int(working_days))
    while rem > 0:
        cur_d += timedelta(days=1)
        if cur_d.weekday() != off_weekday:
            rem -= 1
    return cur_d


def _load_active_season(cur, ref_date: date) -> dict:
    cur.execute(
        "SELECT season_code, season_name_ar, demand_multiplier, capacity_buffer_days "
        "FROM public.bi_seasonal_multipliers "
        "WHERE is_active = TRUE AND start_date <= %s::date AND end_date >= %s::date "
        "ORDER BY demand_multiplier DESC LIMIT 1;",
        (ref_date.isoformat(), ref_date.isoformat()),
    )
    row = cur.fetchone()
    if not row:
        return {"season_code": "NORMAL", "season_name_ar": "موسم اعتيادي", "multiplier": _ONE, "buffer_days": 0}
    return {
        "season_code": str(row["season_code"]),
        "season_name_ar": str(row["season_name_ar"]),
        "multiplier": to_dec(row["demand_multiplier"]),
        "buffer_days": int(row["capacity_buffer_days"] or 0),
    }


def _load_stage_profiles(cur, category: str = "DEFAULT") -> dict[str, tuple[int, int]]:
    cur.execute(
        "SELECT category_code, stage_code, standard_minutes_per_piece, default_daily_minutes "
        "FROM public.bi_stage_capacity_profiles WHERE category_code IN ('DEFAULT', %s);",
        (category or "DEFAULT",),
    )
    prof = {s: (_DEFAULT_STD_MINS[s], 480) for s in STAGES}
    rows = cur.fetchall() or []
    for cat_target in ("DEFAULT", category):
        for r in rows:
            if str(r["category_code"]) == cat_target and r["stage_code"] in prof:
                prof[r["stage_code"]] = (int(r["standard_minutes_per_piece"]), int(r["default_daily_minutes"]))
    return prof


def _compute_capacity_core(cur, ref_date: date, horizon_days: int, category: str = "DEFAULT") -> dict:
    prof = _load_stage_profiles(cur, category)
    season = _load_active_season(cur, ref_date)

    cur.execute(
        "SELECT role, type, COALESCE(daily_capacity_minutes, 480) AS cap_mins "
        "FROM public.employees WHERE LOWER(COALESCE(status, 'active')) = 'active';"
    )
    daily_cap = {s: DEC_0 for s in STAGES}
    staff_cnt = {s: 0 for s in STAGES}
    for e in cur.fetchall() or []:
        stg = _map_stage(f"{e.get('role') or ''} {e.get('type') or ''}")
        daily_cap[stg] = to_dec(daily_cap[stg] + Decimal(int(e["cap_mins"] or 480)))
        staff_cnt[stg] += 1
    for s in STAGES:
        if daily_cap[s] <= DEC_0:
            daily_cap[s] = Decimal(prof[s][1]).quantize(DEC_4)

    cur.execute(
        "SELECT po.stage, po.status, COALESCE(po.pieces_count, 1) AS pieces, "
        "COALESCE(p.standard_labor_minutes, 0) AS prod_mins "
        "FROM public.production_orders po "
        "LEFT JOIN public.products p ON p.id = po.product_id "
        "WHERE LOWER(COALESCE(po.status, 'pending')) <> ALL(%s);",
        (list(_CLOSED_STATUSES),),
    )
    open_load = {s: DEC_0 for s in STAGES}
    open_jobs = 0
    for po in cur.fetchall() or []:
        open_jobs += 1
        pieces = Decimal(max(1, int(po["pieces"] or 1)))
        cur_stg = _map_stage(po.get("stage") or "cutting")
        start_idx = STAGES.index(cur_stg) if cur_stg in STAGES else 0
        prod_override = int(po["prod_mins"] or 0)
        for stg in STAGES[start_idx:]:
            unit_m = Decimal(prod_override) if (stg == "sewing" and prod_override > 0) else Decimal(prof[stg][0])
            open_load[stg] = to_dec(open_load[stg] + unit_m * pieces)

    work_days = max(1, int((Decimal(horizon_days) * Decimal(6) / Decimal(7)).to_integral_value(rounding=ROUND_CEILING)))
    stages_out = []
    max_backlog = DEC_0
    bottleneck = "sewing"
    for s in STAGES:
        eff_load = to_dec(open_load[s] * season["multiplier"])
        horizon_cap = to_dec(daily_cap[s] * Decimal(work_days))
        util = to_dec((eff_load / horizon_cap) * _HUNDRED) if horizon_cap > DEC_0 else _HUNDRED
        b_days = to_dec(eff_load / daily_cap[s]) if daily_cap[s] > DEC_0 else DEC_0
        if b_days >= max_backlog:
            max_backlog = b_days
            bottleneck = s
        stages_out.append({
            "stage": s, "staff_count": staff_cnt[s],
            "daily_capacity_minutes": str(to_dec(daily_cap[s], DEC_4)),
            "open_load_minutes": str(to_dec(open_load[s], DEC_4)),
            "effective_load_minutes": str(to_dec(eff_load, DEC_4)),
            "backlog_days": str(to_dec(b_days, DEC_4)),
            "utilization_pct": str(to_dec(util, DEC_4)),
            "standard_minutes_per_piece": prof[s][0],
        })

    overall_util = max((to_dec(r["utilization_pct"]) for r in stages_out), default=DEC_0)
    status = next((lbl for thr, lbl in ((Decimal(85), "CONGESTED"), (Decimal(65), "ELEVATED")) if overall_util >= thr), "HEALTHY")
    return {
        "as_of_date": ref_date.isoformat(), "horizon_days": int(horizon_days),
        "open_production_orders": open_jobs, "bottleneck_stage": bottleneck,
        "max_backlog_days": str(to_dec(max_backlog, DEC_4)), "utilization_pct": str(to_dec(overall_util, DEC_4)),
        "capacity_status": status,
        "season": {
            "season_code": season["season_code"], "season_name_ar": season["season_name_ar"],
            "demand_multiplier": str(to_dec(season["multiplier"], DEC_4)),
            "capacity_buffer_days": season["buffer_days"],
        },
        "stages": stages_out,
    }


def get_atelier_capacity_snapshot(tenant_id: str, horizon_days: int = 14, ref_date: date | None = None, cur=None) -> dict:
    """Returns daily/weekly atelier capacity vs open workload and active bottleneck stage."""
    target = ref_date or date.today()
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        return _compute_capacity_core(cur, target, max(1, min(90, int(horizon_days or 14))))


def calculate_promised_delivery_date(tenant_id: str, params: dict | None = None, cur=None) -> dict:
    """Computes realistic earliest promised delivery date considering backlog, seasons & Friday off."""
    p = params or {}
    qty = max(1, int(p.get("quantity") or 1))
    category = str(p.get("category") or "DEFAULT").strip() or "DEFAULT"
    is_bespoke = str(p.get("is_bespoke", True)).strip().lower() not in ("0", "false", "no")
    order_dt = date.fromisoformat(str(p["order_date"])) if p.get("order_date") else date.today()
    req_dt = date.fromisoformat(str(p["requested_date"])) if p.get("requested_date") else None

    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        snap = _compute_capacity_core(cur, order_dt, 14, category=category)

    mult = to_dec(snap["season"]["demand_multiplier"])
    peak_days = DEC_0
    bottleneck = snap["bottleneck_stage"]
    for st in snap["stages"]:
        add_mins = Decimal(int(st["standard_minutes_per_piece"]) * qty) * mult
        cap = to_dec(st["daily_capacity_minutes"])
        tot_days = to_dec((to_dec(st["effective_load_minutes"]) + add_mins) / cap) if cap > DEC_0 else Decimal(1)
        if tot_days >= peak_days:
            peak_days = tot_days
            bottleneck = st["stage"]

    fit_buf = 1 if is_bespoke else 0
    work_days = max(1, int(peak_days.to_integral_value(rounding=ROUND_CEILING)) + fit_buf + int(snap["season"]["capacity_buffer_days"]))
    promised = _add_working_days(order_dt, work_days, off_weekday=4)
    feasible = True if req_dt is None else (req_dt >= promised)
    warning_ar = "" if feasible else f"الموعد المطلوب غير واقعي بسبب ضغط مرحلة ({bottleneck})؛ أقرب تسليم آمن هو {promised.isoformat()}"
    return {
        "order_date": order_dt.isoformat(), "quantity": qty, "category": category,
        "promised_date": promised.isoformat(), "working_days_needed": work_days,
        "bottleneck_stage": bottleneck, "utilization_pct": snap["utilization_pct"],
        "season": snap["season"], "requested_date": req_dt.isoformat() if req_dt else None,
        "is_requested_feasible": feasible, "warning_ar": warning_ar,
    }
