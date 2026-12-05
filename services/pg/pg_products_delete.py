# services/pg/pg_products_delete.py
# Safe product and BOM model deletion with strict archive protection (never deletes production orders)

from .db_pool import get_db_cursor, clean_str


def delete_product(payload):
    data = payload.get('data') if isinstance(payload, dict) and isinstance(payload.get('data'), dict) else payload
    pid = clean_str(data.get('id') if isinstance(data, dict) else payload)
    if not pid:
        raise ValueError("معرف الموديل/المنتج مطلوب")
    with get_db_cursor(commit=True) as cur:
        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM public.orders WHERE product_id = %s) +
                (SELECT COUNT(*) FROM public.order_items WHERE product_id = %s) +
                (SELECT COUNT(*) FROM public.production_orders WHERE product_id = %s) AS cnt;
        """, (pid, pid, pid))
        r = cur.fetchone()
        if r and int(r['cnt'] or 0) > 0:
            cur.execute("UPDATE public.products SET status = 'Inactive', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (pid,))
            return {"deleted": False, "archived": True, "success": True, "id": pid, "message": "تم تعطيل وأرشفة الموديل لوجود طلبات مبيعات أو أوامر تشغيل مرتبطة به "}
        cur.execute("DELETE FROM public.products WHERE id = %s;", (pid,))
    return {"deleted": True, "success": True, "id": pid, "message": "تم حذف الموديل بنجاح "}


def delete_bom_model(payload):
    return delete_product(payload)
