# services/pg/pg_mfg_bom_variance.py
# IAS 2 BOM Standard vs Actual Material Variance, Normal/Abnormal Scrap Engine & Yield Report (<= 220 lines)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .pg_wip_accounting import resolve_wip_account
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .journal_lines_helper import post_journal_entry_atomic
from .pg_mfg_bom_queries import (
    CLOSED_PO_STATUSES, resolve_variance_expense_account, fetch_po_actual_consumption,
)
from services.security import assert_period_open
from .pg_mfg_bom_reports import get_production_variance_report

DEC_100 = Decimal("100.0000")


def _lock_po_for_variance(cur, po_ref):
    cur.execute(
        "SELECT * FROM public.production_orders "
        "WHERE id = %s OR production_order_no = %s OR order_id = %s LIMIT 1 FOR UPDATE;",
        (po_ref, po_ref, po_ref),
    )
    po = cur.fetchone()
    if not po:
        raise ValueError(f"أمر التشغيل ({po_ref}) غير موجود")
    if clean_str(po.get("material_source")).upper() == "CUSTOMER_CMT":
        raise ValueError("مخالفة عهدة (CMT): لا يُرحّل انحراف تكلفة مخزون الورشة على أوامر قماش العميل (CUSTOMER_CMT)")
    st_low, stg_low = clean_str(po.get("status")).lower(), clean_str(po.get("stage")).lower()
    if po.get("stock_received") or st_low in CLOSED_PO_STATUSES or stg_low in CLOSED_PO_STATUSES:
        raise ValueError(f"مخالفة IAS 2: أمر التشغيل ({po.get('production_order_no') or po['id']}) مغلق أو مسلّم ولا يمكن تعديل هالكه")
    return dict(po)


def _fetch_bom_map(cur, product_id, size_code):
    if not product_id:
        return {}
    sz = clean_str(size_code) or "DEFAULT"
    cur.execute(
        "SELECT inventory_id, age_size, standard_qty, allowable_scrap_pct, unit "
        "FROM public.product_bom_items "
        "WHERE product_id = %s AND age_size IN (%s, 'DEFAULT') "
        "ORDER BY CASE WHEN age_size = %s THEN 0 ELSE 1 END, inventory_id ASC;",
        (product_id, sz, sz),
    )
    bom_map = {}
    for r in (cur.fetchall() or []):
        if r["inventory_id"] not in bom_map:
            bom_map[r["inventory_id"]] = dict(r)
    return bom_map


def _normalize_scrap_items(data):
    raw_items = data.get("items") or data.get("scrap_items")
    if isinstance(raw_items, list) and raw_items:
        items = raw_items
    elif data.get("inventory_id") or data.get("fabric_id"):
        items = [{"inventory_id": data.get("inventory_id") or data.get("fabric_id"), "scrap_qty": data.get("scrap_qty", 0), "notes": data.get("notes")}]
    else:
        raise ValueError("يجب تحديد صنف واحد على الأقل (inventory_id و scrap_qty) لتسجيل الهالك والانحراف")

    merged = {}
    for itm in items:
        iid = clean_str(itm.get("inventory_id") or itm.get("fabric_id"))
        if not iid:
            raise ValueError("معرف الخامة (inventory_id) مطلوب في كل بند هالك")
        sq = to_dec(itm.get("scrap_qty", 0))
        if sq < DEC_0:
            raise ValueError("كمية الهالك (scrap_qty) لا يمكن أن تكون سالبة")
        prev = merged.get(iid)
        merged[iid] = {
            "inventory_id": iid,
            "scrap_qty": to_dec((prev["scrap_qty"] if prev else DEC_0) + sq),
            "notes": clean_str(itm.get("notes") or (prev["notes"] if prev else "")) or None,
        }
    return [merged[k] for k in sorted(merged.keys())]


def record_scrap_and_post_variance(payload, actor=None, cur=None):
    """Records actual scrap vs BOM standard, capitalizes normal scrap in WIP, and expenses abnormal/unfavorable variance."""
    data = (payload or {}).get("data") or (payload or {})
    po_ref = clean_str(data.get("production_order_id") or data.get("production_order_no") or data.get("po_id") or data.get("order_id"))
    if not po_ref:
        raise ValueError("معرف أمر التشغيل (production_order_id) مطلوب")
    tx_date = clean_str(data.get("date") or data.get("entry_date") or "") or today_str()
    scrap_items = _normalize_scrap_items(data)

    def _run(c):
        assert_period_open(c, tx_date)
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))
        po = _lock_po_for_variance(c, po_ref)
        po_id, po_no = po["id"], po.get("production_order_no") or po["id"]
        pieces = max(1, int(po.get("pieces_count") or 1))
        pieces_dec = to_dec(pieces)

        inv_ids = [x["inventory_id"] for x in scrap_items]
        c.execute("SELECT id, name, unit_cost FROM public.inventory WHERE id = ANY(%s) ORDER BY id ASC FOR UPDATE;", (inv_ids,))
        inv_map = {r["id"]: dict(r) for r in (c.fetchall() or [])}
        missing = sorted(set(inv_ids) - set(inv_map.keys()))
        if missing:
            raise ValueError(f"خامات غير موجودة في المخزون: {', '.join(missing)}")

        actuals = fetch_po_actual_consumption(c, po)
        bom_map = _fetch_bom_map(c, po.get("product_id") or po.get("model_id"), po.get("size_code"))
        wip_open = max(
            DEC_0,
            to_dec(to_dec(po.get("wip_material_cost")) + to_dec(po.get("wip_labor_cost")) + to_dec(po.get("wip_overhead_cost")) - to_dec(po.get("wip_cleared_amount"))),
        )
        base_curr = resolve_base_currency(c)
        wip_acc = resolve_leaf_account(c, resolve_wip_account(c, "ACC-105-05"), base_curr)
        var_acc = resolve_variance_expense_account(c)

        posted_rows, total_expensed, total_normal = [], DEC_0, DEC_0
        for item in scrap_items:
            iid, scrap_q = item["inventory_id"], item["scrap_qty"]
            act = actuals.get(iid) or {"actual_qty": DEC_0, "actual_cost": DEC_0, "avg_unit_cost": to_dec(inv_map[iid].get("unit_cost"))}
            actual_q = act["actual_qty"]
            if actual_q <= DEC_0:
                raise ValueError(f"لم يتم صرف كمية فعلية من الخامة ({inv_map[iid]['name']}) على أمر التشغيل {po_no}")
            if scrap_q > actual_q:
                raise ValueError(f"كمية الهالك ({scrap_q}) تتجاوز الكمية المصروفة فعلياً ({actual_q}) للخامة ({inv_map[iid]['name']})")

            u_cost = act["avg_unit_cost"] if act["avg_unit_cost"] > DEC_0 else to_dec(inv_map[iid].get("unit_cost"))
            bom = bom_map.get(iid)
            std_total = to_dec(to_dec(bom["standard_qty"]) * pieces_dec) if bom else actual_q
            allow_scrap_q = to_dec((std_total * (to_dec(bom["allowable_scrap_pct"]) if bom else DEC_0)) / DEC_100)
            norm_cost = to_dec(min(scrap_q, allow_scrap_q) * u_cost)
            abn_cost = to_dec(max(DEC_0, to_dec(scrap_q - allow_scrap_q)) * u_cost)
            usage_var_cost = to_dec(to_dec((actual_q - scrap_q) - std_total) * u_cost)
            exp_cost = min(to_dec(abn_cost + max(DEC_0, usage_var_cost)), max(DEC_0, to_dec(wip_open - total_expensed)))

            je_id, je_no = None, None
            if exp_cost > DEC_0:
                je_id, je_no = generate_id("JV"), get_next_sequence_number(c, "JV", fallback_prefix="JV-")
                desc = f"ترحيل هالك غير طبيعي وانحراف تصنيع ({inv_map[iid]['name']}) لأمر التشغيل {po_no}"
                post_journal_entry_atomic(
                    c, entry_id=je_id, entry_no=je_no, entry_date=tx_date, description=desc,
                    debit_account_id=var_acc, credit_account_id=wip_acc,
                    amount=exp_cost, base_amount=exp_cost, ref_type="MfgScrapVariance", ref_id=po_id,
                    currency=base_curr, notes=item["notes"] or desc, created_by=uid,
                    lines=[
                        (var_acc, f"مدين - هالك غير طبيعي وانحراف تصنيع {po_no}", exp_cost, DEC_0, exp_cost, DEC_0),
                        (wip_acc, f"دائن - استبعاد الهالك غير الطبيعي من WIP ({po_no})", DEC_0, exp_cost, DEC_0, exp_cost),
                    ],
                )
                total_expensed = to_dec(total_expensed + exp_cost)

            total_normal = to_dec(total_normal + norm_cost)
            log_id = generate_id("VAR")
            c.execute(
                "INSERT INTO public.production_variance_logs "
                "(id, production_order_id, inventory_id, pieces_count, unit_cost, standard_qty, allowable_scrap_qty, "
                "actual_qty, scrap_qty, normal_scrap_cost, abnormal_scrap_cost, material_usage_variance, "
                "expensed_variance_cost, journal_entry_id, status, notes, created_by) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'POSTED', %s, %s) "
                "RETURNING id, status;",
                (log_id, po_id, iid, pieces, u_cost, std_total, allow_scrap_q, actual_q, scrap_q,
                 norm_cost, abn_cost, usage_var_cost, exp_cost, je_id, item["notes"], uid),
            )
            ins = c.fetchone()
            posted_rows.append({
                "id": ins["id"], "production_order_id": po_id, "inventory_id": iid, "material_name": inv_map[iid]["name"],
                "standard_qty": float(std_total), "allowable_scrap_qty": float(allow_scrap_q), "actual_qty": float(actual_q),
                "scrap_qty": float(scrap_q), "normal_scrap_cost": float(norm_cost), "abnormal_scrap_cost": float(abn_cost),
                "material_usage_variance": float(usage_var_cost), "expensed_variance_cost": float(exp_cost),
                "journal_entry_id": je_id, "entry_no": je_no, "status": ins["status"],
            })

        if total_expensed > DEC_0:
            c.execute(
                "UPDATE public.production_orders SET wip_cleared_amount = COALESCE(wip_cleared_amount, 0.0) + %s, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
                (total_expensed, po_id),
            )
            refresh_chart_balances_atomic(c)

        log_audit_event(
            entity_type="production_variance_logs", entity_id=po_id, action="POST_VARIANCE",
            new_values={"po_no": po_no, "items": len(posted_rows), "expensed": str(total_expensed), "normal_capitalized": str(total_normal)},
            user_id=uid, document_no=po_no,
            details=f"ترحيل انحرافات التصنيع والهالك لأمر التشغيل {po_no} (مصروف فترة: {total_expensed})", cur=c,
        )
        return {
            "production_order_id": po_id, "production_order_no": po_no, "variance_account_id": var_acc,
            "wip_account_id": wip_acc, "total_normal_scrap_capitalized": float(total_normal),
            "total_expensed_variance": float(total_expensed),
            "remaining_wip_open": float(max(DEC_0, to_dec(wip_open - total_expensed))),
            "rows": posted_rows, "count": len(posted_rows),
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=True) as c:
        return _run(c)
