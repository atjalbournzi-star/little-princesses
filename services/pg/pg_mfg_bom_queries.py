# services/pg/pg_mfg_bom_queries.py
# Standard BOM CRUD & Production Actual Material Consumption Queries (<= 220 lines, Static SQL)

from decimal import Decimal, InvalidOperation
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_leaf_account
from .pg_audit import log_audit_event, resolve_active_user_id

CLOSED_PO_STATUSES = ("completed", "delivered", "cancelled", "canceled", "returned", "تم التسليم", "ملغي", "ملغى")


def resolve_variance_expense_account(cur):
    """Resolves IAS 2 Manufacturing Variance & Abnormal Scrap expense account (ACC-510)."""
    base_curr = resolve_base_currency(cur)
    cur.execute(
        "SELECT id FROM public.chart_of_accounts "
        "WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (id = 'ACC-510' OR account_code = '510' OR account_category = 'Manufacturing_Variance') "
        "ORDER BY CASE WHEN id = 'ACC-510' THEN 0 ELSE 1 END, account_code ASC LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("حساب انحرافات التصنيع والهالك غير الطبيعي (ACC-510) غير معرف في شجرة الحسابات")
    return resolve_leaf_account(cur, row["id"], base_curr)


def _parse_dec_field(raw, field_name, allow_zero=False):
    try:
        val = to_dec(Decimal(str(raw).strip()))
    except (InvalidOperation, ValueError, TypeError, AttributeError):
        raise ValueError(f"قيمة الحقل ({field_name}) غير صالحة")
    if (allow_zero and val < DEC_0) or (not allow_zero and val <= DEC_0):
        raise ValueError(f"قيمة الحقل ({field_name}) خارج النطاق المسموح")
    return val


def upsert_product_bom_item(payload, actor=None, cur=None):
    """Creates or updates a standard BOM line for (product_id, inventory_id, age_size)."""
    data = (payload or {}).get("data") or (payload or {})
    product_id = clean_str(data.get("product_id") or data.get("model_id"))
    inventory_id = clean_str(data.get("inventory_id") or data.get("fabric_id"))
    age_size = clean_str(data.get("age_size") or data.get("size_code") or "DEFAULT") or "DEFAULT"
    unit = clean_str(data.get("unit") or "متر") or "متر"
    notes = clean_str(data.get("notes") or "") or None
    if not product_id or not inventory_id:
        raise ValueError("معرف الموديل (product_id) ومعرف الخامة (inventory_id) مطلوبان لتعريف BOM")

    std_qty = _parse_dec_field(data.get("standard_qty"), "standard_qty", allow_zero=False)
    scrap_pct = _parse_dec_field(data.get("allowable_scrap_pct", 0), "allowable_scrap_pct", allow_zero=True)
    if scrap_pct > Decimal("100.0000"):
        raise ValueError("نسبة الهالك المسموح به (allowable_scrap_pct) لا يمكن أن تتجاوز 100%")

    def _run(c):
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))
        c.execute("SELECT id, model_name FROM public.products WHERE id = %s LIMIT 1;", (product_id,))
        prod = c.fetchone()
        if not prod:
            raise ValueError(f"الموديل ({product_id}) غير موجود")
        c.execute("SELECT id, name, unit FROM public.inventory WHERE id = %s LIMIT 1;", (inventory_id,))
        inv = c.fetchone()
        if not inv:
            raise ValueError(f"الصنف المخزني ({inventory_id}) غير موجود")
        bom_id = clean_str(data.get("id")) or generate_id("BOM")
        c.execute(
            "INSERT INTO public.product_bom_items "
            "(id, product_id, inventory_id, age_size, standard_qty, allowable_scrap_pct, unit, notes, created_by, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP) "
            "ON CONFLICT (tenant_id, product_id, inventory_id, age_size) DO UPDATE SET "
            "standard_qty = EXCLUDED.standard_qty, allowable_scrap_pct = EXCLUDED.allowable_scrap_pct, "
            "unit = EXCLUDED.unit, notes = EXCLUDED.notes, updated_at = CURRENT_TIMESTAMP "
            "RETURNING id, product_id, inventory_id, age_size, standard_qty, allowable_scrap_pct, unit, notes, created_at, updated_at;",
            (bom_id, product_id, inventory_id, age_size, std_qty, scrap_pct, unit or inv.get("unit") or "متر", notes, uid),
        )
        saved = dict(c.fetchone())
        log_audit_event(
            entity_type="product_bom_items", entity_id=saved["id"], action="UPSERT",
            new_values={"product_id": product_id, "inventory_id": inventory_id, "age_size": age_size, "standard_qty": str(std_qty), "allowable_scrap_pct": str(scrap_pct)},
            user_id=uid, document_no=saved["id"],
            details=f"تحديث معيار BOM للموديل {prod.get('model_name') or product_id} ({age_size})", cur=c,
        )
        return {
            **saved,
            "standard_qty": float(to_dec(saved["standard_qty"])),
            "allowable_scrap_pct": float(to_dec(saved["allowable_scrap_pct"])),
            "created_at": str(saved["created_at"]) if saved.get("created_at") else None,
            "updated_at": str(saved["updated_at"]) if saved.get("updated_at") else None,
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=True) as c:
        return _run(c)


def get_product_bom_items(params=None, cur=None):
    """Lists standard BOM items filtered by optional product_id, inventory_id, and age_size."""
    p = params or {}
    pid = clean_str(p.get("product_id") or "") or None
    iid = clean_str(p.get("inventory_id") or "") or None
    age = clean_str(p.get("age_size") or p.get("size_code") or "") or None

    def _run(c):
        c.execute(
            "SELECT b.id, b.product_id, pr.model_name, b.inventory_id, iv.name AS material_name, "
            "iv.unit_cost, b.age_size, b.standard_qty, b.allowable_scrap_pct, b.unit, b.notes, b.updated_at "
            "FROM public.product_bom_items b "
            "LEFT JOIN public.products pr ON pr.id = b.product_id "
            "LEFT JOIN public.inventory iv ON iv.id = b.inventory_id "
            "WHERE (%s::text IS NULL OR b.product_id = %s) "
            "AND (%s::text IS NULL OR b.inventory_id = %s) "
            "AND (%s::text IS NULL OR b.age_size = %s) "
            "ORDER BY b.product_id ASC, b.age_size ASC, b.inventory_id ASC;",
            (pid, pid, iid, iid, age, age),
        )
        return [
            {
                **dict(r),
                "unit_cost": float(to_dec(r.get("unit_cost"))),
                "standard_qty": float(to_dec(r.get("standard_qty"))),
                "allowable_scrap_pct": float(to_dec(r.get("allowable_scrap_pct"))),
                "updated_at": str(r["updated_at"]) if r.get("updated_at") else None,
            }
            for r in (c.fetchall() or [])
        ]

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)


def delete_product_bom_item(bom_id, actor=None, cur=None):
    """Deletes a BOM line by id with audit logging."""
    bid = clean_str(bom_id)
    if not bid:
        raise ValueError("معرف بند قائمة المواد (bom_id) مطلوب للحذف")

    def _run(c):
        uid = resolve_active_user_id(c, clean_str(actor or ""))
        c.execute("DELETE FROM public.product_bom_items WHERE id = %s RETURNING id, product_id, inventory_id, age_size;", (bid,))
        row = c.fetchone()
        if not row:
            raise ValueError(f"بند BOM ({bid}) غير موجود")
        log_audit_event(
            entity_type="product_bom_items", entity_id=bid, action="DELETE",
            old_values=dict(row), user_id=uid, document_no=bid,
            details=f"حذف بند BOM {bid}", cur=c,
        )
        return {"deleted": True, "id": bid}

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=True) as c:
        return _run(c)


def fetch_po_actual_consumption(cur, po_row):
    """Aggregates actual PRODUCTION_CONSUMPTION quantities and weighted avg unit_cost per inventory_id."""
    refs = list({
        x for x in (
            clean_str(po_row.get("id")),
            clean_str(po_row.get("production_order_no")),
            clean_str(po_row.get("order_id")),
            clean_str(po_row.get("production_order_no")).replace("PO-", ""),
        ) if x
    })
    cur.execute(
        "SELECT COALESCE(inventory_id, fabric_id) AS inventory_id, "
        "COALESCE(SUM(ABS(quantity)), 0) AS actual_qty, "
        "COALESCE(SUM(ABS(total_cost)), 0) AS actual_cost "
        "FROM public.inventory_transactions "
        "WHERE transaction_type = 'PRODUCTION_CONSUMPTION' "
        "AND reference_id = ANY(%s) "
        "AND COALESCE(inventory_id, fabric_id) IS NOT NULL "
        "GROUP BY COALESCE(inventory_id, fabric_id);",
        (refs,),
    )
    out = {}
    for r in (cur.fetchall() or []):
        aq, ac = to_dec(r["actual_qty"]), to_dec(r["actual_cost"])
        out[r["inventory_id"]] = {
            "actual_qty": aq,
            "actual_cost": ac,
            "avg_unit_cost": to_dec(ac / aq) if aq > DEC_0 else DEC_0,
        }
    return out
