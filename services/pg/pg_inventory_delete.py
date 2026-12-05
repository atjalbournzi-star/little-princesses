# services/pg/pg_inventory_delete.py
# IFRS-compliant inventory deletion guard (blocks deletion if stock or movements exist)

from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec


def delete_inventory(payload):
    """حذف بطاقة صنف مخزني خالٍ فقط مع حظر الحذف الفيزيائي لسجل الحركات (IFRS)"""
    data = payload.get('data') or payload
    iid = clean_str(data.get('id') or data.get('item_id'))
    if not iid:
        raise ValueError("معرّف الصنف المخزني مطلوب للحذف")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, name, quantity, reserved_qty FROM inventory WHERE id = %s LIMIT 1 FOR UPDATE;", (iid,))
        item = cur.fetchone()
        if not item:
            raise ValueError(f"الصنف المخزني غير موجود: {iid}")

        if to_dec(item['quantity']) != DEC_0 or to_dec(item['reserved_qty']) != DEC_0:
            raise ValueError(f"محظور حوكمياً (IFRS): لا يمكن حذف الصنف [{item['name']}] لوجود رصيد حالي أو محجوز.")

        cur.execute("SELECT COUNT(*) AS cnt FROM inventory_transactions WHERE inventory_id = %s;", (iid,))
        if int((cur.fetchone() or {}).get('cnt') or 0) > 0:
            raise ValueError(f"محظور حوكمياً (IFRS): لا يمكن حذف الصنف [{item['name']}] لوجود حركات مخزنية مسجلة عليه؛ استخدم الأرشفة.")

        cur.execute("SELECT COUNT(*) AS cnt FROM purchase_items WHERE inventory_id = %s;", (iid,))
        if int((cur.fetchone() or {}).get('cnt') or 0) > 0:
            raise ValueError(f"محظور حوكمياً (IFRS): لا يمكن حذف الصنف [{item['name']}] لارتباطه بفواتير مشتريات.")

        cur.execute("DELETE FROM warehouse_stock WHERE inventory_id = %s AND quantity = 0 AND reserved_qty = 0;", (iid,))
        cur.execute("DELETE FROM inventory WHERE id = %s;", (iid,))
    return {"deleted": True, "id": iid}
