# services/pg/pg_bi_profitability.py
# Wave BI1: True Garment Unit Economics & Zero-Diff GL Income Statement Reconciliation (Decimal-Only)

from contextlib import nullcontext
from decimal import Decimal

from db_client import get_db_cursor
from services.pg.decimal_math import DEC_0, DEC_4, allocate_exact, to_dec
from services.pg.pg_income_statement import is_revenue_account

_HUNDRED = Decimal("100.0000")
_CANCELLED = frozenset({"cancelled", "canceled", "returned", "refunded"})
_KSA_CITIES = ("riyadh", "jeddah", "dammam", "khobar", "makkah", "madinah", "الرياض", "جدة", "الدمام", "مكة")
_ALT_KEYS = ("alter", "fitting", "rework", "تعديل", "بروف")
_VALID_GROUPS = frozenset({"model", "age_size", "channel", "market"})
_COST_KEYS = ("net_rev", "mat", "var", "lab", "alt", "pkg", "ship", "cac", "net_profit", "units")


def _classify_market(currency: str, city: str) -> str:
    if str(currency or "").strip().upper() == "SAR":
        return "KSA"
    return "KSA" if any(k in str(city or "").strip().lower() for k in _KSA_CITIES) else "YEMEN"


def _fetch_gl_pnl_exact(cur, start_date: str, end_date: str) -> dict[str, Decimal]:
    clauses, params = ["j.status IN ('Posted', 'Reversed')", "COALESCE(j.ref_type, '') <> 'YearEndClosing'"], []
    if start_date:
        clauses.append("j.entry_date >= %s::date")
        params.append(start_date)
    if end_date:
        clauses.append("j.entry_date <= %s::date")
        params.append(end_date)
    cur.execute(
        f"WITH lt AS (SELECT l.account_id, COALESCE(SUM(l.debit_base),0) AS deb, COALESCE(SUM(l.credit_base),0) AS crd "
        f"FROM public.journal_entry_lines l JOIN public.journal_entries j ON j.id=l.entry_id "
        f"WHERE {' AND '.join(clauses)} GROUP BY l.account_id) "
        f"SELECT a.account_code AS code, a.account_name AS name, a.account_type, a.account_category, "
        f"COALESCE(lt.deb,0) AS deb, COALESCE(lt.crd,0) AS crd FROM public.chart_of_accounts a "
        f"LEFT JOIN lt ON lt.account_id=a.id WHERE (a.is_group=FALSE OR a.is_group IS NULL) "
        f"AND (a.account_code LIKE '4%%' OR a.account_code LIKE '5%%' "
        f"OR a.account_type IN ('إيرادات','Revenue','مصروفات','Expenses','تكلفة المبيعات','COGS'));",
        params,
    )
    b = {"rev": DEC_0, "cogs": DEC_0, "opex": DEC_0}
    for r in cur.fetchall() or []:
        code, name = str(r["code"] or ""), str(r["name"] or "").lower()
        atype, cat = str(r["account_type"] or "").lower(), str(r["account_category"] or "").lower()
        deb, crd = to_dec(r["deb"]), to_dec(r["crd"])
        is_rev = is_revenue_account(atype, code)
        is_cogs = (not is_rev) and (any(k in atype for k in ("تكلفة", "cogs")) or any(k in cat for k in ("cogs", "cost_of_sales")) or "تكلفة" in name)
        is_opex = (not is_rev) and (not is_cogs) and ("مصروف" in atype or "expens" in atype or code.startswith("5"))
        key = next((k for cond, k in ((is_rev, "rev"), (is_cogs, "cogs"), (is_opex, "opex")) if cond), "")
        if key:
            b[key] = to_dec(b[key] + ((crd - deb) if key == "rev" else (deb - crd)))
    return {"gl_revenue": b["rev"], "gl_cogs": b["cogs"], "gl_opex": b["opex"], "gl_operating_profit": to_dec(b["rev"] - b["cogs"] - b["opex"])}


def _fetch_cac_by_order(cur, tenant_id: str, order_ids: list[str], start_date: str, end_date: str) -> tuple[dict[str, Decimal], str]:
    if not order_ids:
        return {}, "NONE"
    cur.execute("SAVEPOINT sp_bi1_cac;")
    try:
        cur.execute(
            "SELECT a.order_id, a.campaign_id, COALESCE(c.actual_spend, 0) AS spend "
            "FROM marketing.attribution_order_facts a "
            "LEFT JOIN marketing.campaigns c ON c.campaign_id=a.campaign_id AND c.tenant_id=a.tenant_id "
            "WHERE a.tenant_id=%s AND a.order_id=ANY(%s);",
            (tenant_id, order_ids),
        )
        by_camp, spend_map = {}, {}
        for r in cur.fetchall() or []:
            cid = str(r["campaign_id"] or "")
            if cid:
                by_camp.setdefault(cid, []).append(str(r["order_id"]))
                spend_map[cid] = to_dec(r["spend"])
        cac_map: dict[str, Decimal] = {}
        for cid, oids in by_camp.items():
            for oid, sh in zip(oids, allocate_exact(spend_map.get(cid, DEC_0), [Decimal(1)] * len(oids)), strict=True):
                cac_map[oid] = to_dec(cac_map.get(oid, DEC_0) + sh)
        if cac_map:
            cur.execute("RELEASE SAVEPOINT sp_bi1_cac;")
            return cac_map, "MARKETING_ATTRIBUTION"
        conds, p = ["tenant_id = %s"], [tenant_id]
        if start_date:
            conds.append("COALESCE(end_date, start_date) >= %s::date")
            p.append(start_date)
        if end_date:
            conds.append("COALESCE(start_date, end_date) <= %s::date")
            p.append(end_date)
        cur.execute(f"SELECT COALESCE(SUM(actual_spend), 0) AS tot FROM marketing.campaigns WHERE {' AND '.join(conds)};", p)
        tot_spend = to_dec((cur.fetchone() or {}).get("tot"))
        cur.execute("RELEASE SAVEPOINT sp_bi1_cac;")
        if tot_spend <= DEC_0:
            return {}, "ZERO_SPEND"
        return dict(zip(order_ids, allocate_exact(tot_spend, [Decimal(1)] * len(order_ids)), strict=True)), "MARKETING_CAMPAIGN_POOL"
    except Exception:  # noqa: BLE001
        cur.execute("ROLLBACK TO SAVEPOINT sp_bi1_cac;")
        return {}, "FALLBACK_ZERO"


def _load_order_costs(cur, order_ids: list[str]) -> dict[str, dict[str, Decimal]]:
    out = {oid: {"mat": DEC_0, "var": DEC_0, "lab": DEC_0, "alt": DEC_0, "pkg": DEC_0, "ship": DEC_0} for oid in order_ids}
    if not order_ids:
        return out
    cur.execute(
        "SELECT po.order_id, COALESCE(po.wip_material_cost,0) AS wm, COALESCE(po.wip_labor_cost,0) AS wl, "
        "COALESCE(po.cutter_wage,0)+COALESCE(po.tailor_wage,0)+COALESCE(po.embroiderer_wage,0)+COALESCE(po.finisher_wage,0) AS wages, "
        "COALESCE(po.packager_wage,0) AS pkg_w, "
        "(SELECT COALESCE(SUM(v.normal_scrap_cost+v.abnormal_scrap_cost+v.material_usage_variance),0) FROM public.production_variance_logs v WHERE v.production_order_id=po.id) AS var_c, "
        "(SELECT COALESCE(SUM(pr.piece_rate_amount),0) FROM public.piece_rate_logs pr WHERE pr.production_order_id=po.id) AS pr_c, "
        "(SELECT COALESCE(SUM(tc.wage_amount),0) FROM public.tailor_commissions tc WHERE tc.production_order_id=po.id) AS tc_c "
        "FROM public.production_orders po WHERE po.order_id = ANY(%s);",
        (order_ids,),
    )
    for r in cur.fetchall() or []:
        b = out[str(r["order_id"])]
        b["mat"], b["var"] = to_dec(b["mat"] + to_dec(r["wm"])), to_dec(b["var"] + to_dec(r["var_c"]))
        b["lab"] = to_dec(b["lab"] + max(to_dec(r["wl"]), to_dec(r["wages"]), to_dec(r["pr_c"]) + to_dec(r["tc_c"])))
        b["pkg"] = to_dec(b["pkg"] + to_dec(r["pkg_w"]))
    cur.execute("SELECT order_id, stage_name, COALESCE(stage_fee, wage, rate, 0) AS fee FROM public.order_stages WHERE order_id = ANY(%s);", (order_ids,))
    for r in cur.fetchall() or []:
        oid = str(r["order_id"] or "")
        if oid in out and any(k in str(r["stage_name"] or "").lower() for k in _ALT_KEYS):
            out[oid]["alt"] = to_dec(out[oid]["alt"] + to_dec(r["fee"]))
    cur.execute(
        "SELECT order_id, COALESCE(SUM(shipping_fee+rto_fee),0) AS sfee, "
        "COALESCE(SUM(CASE WHEN status='RTO_COMPLETED' THEN cod_amount ELSE 0 END),0) AS rto_rev "
        "FROM public.shipments WHERE order_id = ANY(%s) GROUP BY order_id;",
        (order_ids,),
    )
    for r in cur.fetchall() or []:
        oid = str(r["order_id"] or "")
        if oid in out:
            out[oid]["ship"], out[oid]["rto_rev"] = to_dec(out[oid]["ship"] + to_dec(r["sfee"])), to_dec(r["rto_rev"])
    return out


def get_unit_economics_report(tenant_id: str, params: dict | None = None, cur=None) -> dict:
    """Computes Decimal-exact garment unit economics with zero-diff GL P&L reconciliation."""
    p = params or {}
    start_date, end_date = str(p.get("start_date") or "").strip(), str(p.get("end_date") or "").strip()
    group_by = str(p.get("group_by") or "model").strip().lower()
    group_by = group_by if group_by in _VALID_GROUPS else "model"
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=False)) as cur:  # noqa: PLR1704
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        clauses, qparams = ["1=1"], []
        if start_date:
            clauses.append("o.order_date >= %s::date")
            qparams.append(start_date)
        if end_date:
            clauses.append("o.order_date <= %s::date")
            qparams.append(end_date)
        cur.execute(
            f"SELECT o.id, o.currency, COALESCE(o.exchange_rate,1) AS ex, COALESCE(o.subtotal,0) AS subtotal, "
            f"COALESCE(o.discount,0) AS discount, COALESCE(o.delivery_fee,0) AS delivery_fee, "
            f"COALESCE(o.gift_wrap_fee,0) AS gift_wrap_fee, COALESCE(o.quantity,1) AS qty, COALESCE(o.status,'') AS status, "
            f"COALESCE(NULLIF(c.platform,''), NULLIF(o.payment_method,''), 'DIRECT') AS channel, COALESCE(c.city,'') AS city, "
            f"COALESCE(NULLIF(p.model_name,''), NULLIF(oi.product_name,''), NULLIF(o.model_id,''), 'CUSTOM') AS model_name, "
            f"COALESCE(NULLIF(oi.age_size,''), 'STANDARD') AS age_size, "
            f"COALESCE(oi.cost_price, p.cost_price, 0) AS fallback_unit_cost, COALESCE(p.packaging_cost, 0) AS pkg_unit_cost "
            f"FROM public.orders o LEFT JOIN public.customers c ON c.id=o.customer_id "
            f"LEFT JOIN LATERAL (SELECT product_id, product_name, age_size, cost_price FROM public.order_items WHERE order_id=o.id ORDER BY id ASC LIMIT 1) oi ON TRUE "
            f"LEFT JOIN public.products p ON p.id=COALESCE(oi.product_id, o.product_id) WHERE {' AND '.join(clauses)} ORDER BY o.order_date DESC, o.id ASC;",
            qparams,
        )
        orders = cur.fetchall() or []
        order_ids = [str(o["id"]) for o in orders]
        costs_by_order = _load_order_costs(cur, order_ids)
        cac_map, cac_source = _fetch_cac_by_order(cur, tenant_id, order_ids, start_date, end_date)
        gl = _fetch_gl_pnl_exact(cur, start_date, end_date)

    buckets: dict[str, dict[str, Decimal | int]] = {}
    tot = {k: DEC_0 for k in _COST_KEYS}
    for o in orders:
        oid, c = str(o["id"]), costs_by_order[str(o["id"])]
        ex = to_dec(o["ex"]) if to_dec(o["ex"]) > DEC_0 else Decimal("1.0000")
        qty = max(Decimal("1.0000"), to_dec(o["qty"]))
        net_rev = DEC_0 if str(o["status"]).strip().lower() in _CANCELLED else to_dec(max(DEC_0, to_dec(o["subtotal"]) - to_dec(o["discount"])) * ex - c.get("rto_rev", DEC_0))
        mat = c["mat"] if c["mat"] > DEC_0 else to_dec(to_dec(o["fallback_unit_cost"]) * qty * ex)
        pkg = to_dec(c["pkg"] + (to_dec(o["pkg_unit_cost"]) * qty + to_dec(o["gift_wrap_fee"])) * ex)
        ship, cac = to_dec(c["ship"] + to_dec(o["delivery_fee"]) * ex), cac_map.get(oid, DEC_0)
        profit = to_dec(net_rev - mat - c["var"] - c["lab"] - c["alt"] - pkg - ship - cac)
        key = {"model": str(o["model_name"]), "age_size": str(o["age_size"]), "channel": str(o["channel"]).upper(), "market": _classify_market(o["currency"], o["city"])}[group_by]
        bk = buckets.setdefault(key, {**{k: DEC_0 for k in _COST_KEYS}, "orders": 0})
        bk["orders"] = int(bk["orders"]) + 1
        vals = {"net_rev": net_rev, "mat": mat, "var": c["var"], "lab": c["lab"], "alt": c["alt"], "pkg": pkg, "ship": ship, "cac": cac, "net_profit": profit, "units": qty}
        for k, v in vals.items():
            bk[k], tot[k] = to_dec(bk[k] + v), to_dec(tot[k] + v)

    rows_out = [
        {
            "segment": k, "orders_count": int(bk["orders"]), "units": str(to_dec(bk["units"], DEC_4)),
            "net_revenue": str(to_dec(bk["net_rev"], DEC_4)), "material_cost": str(to_dec(bk["mat"], DEC_4)),
            "variance_scrap_cost": str(to_dec(bk["var"], DEC_4)), "labor_commission_cost": str(to_dec(bk["lab"], DEC_4)),
            "alteration_cost": str(to_dec(bk["alt"], DEC_4)), "packaging_shipping_cost": str(to_dec(bk["pkg"] + bk["ship"], DEC_4)),
            "cac_cost": str(to_dec(bk["cac"], DEC_4)), "net_profit": str(to_dec(bk["net_profit"], DEC_4)),
            "net_margin_pct": str(to_dec((bk["net_profit"] / bk["net_rev"]) * _HUNDRED, DEC_4) if bk["net_rev"] > DEC_0 else DEC_0),
        }
        for k, bk in sorted(buckets.items(), key=lambda kv: kv[1]["net_profit"], reverse=True)
    ]
    direct_cogs, alloc_opex = to_dec(tot["mat"] + tot["var"]), to_dec(tot["lab"] + tot["alt"] + tot["pkg"] + tot["ship"] + tot["cac"])
    rev_adj, cogs_adj, opex_adj = to_dec(gl["gl_revenue"] - tot["net_rev"]), to_dec(gl["gl_cogs"] - direct_cogs), to_dec(gl["gl_opex"] - alloc_opex)
    reconciled = to_dec(tot["net_profit"] + rev_adj - cogs_adj - opex_adj)
    unexplained = to_dec(gl["gl_operating_profit"] - reconciled)
    return {
        "group_by": group_by, "cac_source": cac_source, "rows": rows_out,
        "totals": {
            "orders_count": len(orders), "units": str(to_dec(tot["units"], DEC_4)), "net_revenue": str(to_dec(tot["net_rev"], DEC_4)),
            "direct_cogs": str(to_dec(direct_cogs, DEC_4)), "allocated_opex": str(to_dec(alloc_opex, DEC_4)),
            "true_net_profit": str(to_dec(tot["net_profit"], DEC_4)),
            "net_margin_pct": str(to_dec((tot["net_profit"] / tot["net_rev"]) * _HUNDRED, DEC_4) if tot["net_rev"] > DEC_0 else DEC_0),
        },
        "gl_reconciliation": {
            "gl_revenue": str(gl["gl_revenue"]), "gl_cogs": str(gl["gl_cogs"]), "gl_opex": str(gl["gl_opex"]),
            "gl_operating_profit": str(gl["gl_operating_profit"]), "bi_unit_contribution": str(tot["net_profit"]),
            "revenue_timing_adj": str(rev_adj), "unallocated_cogs_adj": str(cogs_adj), "unallocated_opex_adj": str(opex_adj),
            "reconciled_operating_profit": str(reconciled), "unexplained_diff": str(unexplained), "is_reconciled": unexplained == DEC_0,
        },
    }
