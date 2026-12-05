# services/pg/pg_warehouses_write.py
# Warehouse write operations: add, update, toggle status, and safe empty deletion

import logging
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec

logger = logging.getLogger("LittlePrincesses_PG_Warehouses_Write")


def _clean_wh_dict(wh):
    return {k: str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v for k, v in wh.items()}


def add_warehouse(payload):
    """إضافة مستودع جديد وربطه بشجرة الحسابات (حساب جرد فرعي) تلقائياً"""
    data = payload.get("data") or payload
    name = clean_str(data.get("name") or data.get("warehouse_name") or "")
    if not name:
        raise ValueError("اسم المستودع مطلوب ولا يمكن أن يكون فارغاً")
    raw_code = clean_str(data.get("code") or data.get("warehouse_code") or "")
    if not raw_code:
        raise ValueError("رمز/كود المستودع مطلوب")
    code = raw_code.upper().strip()
    if not code.startswith("WH-"):
        code = f"WH-{code}"
    location = clean_str(data.get("location") or "")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id FROM warehouses WHERE code = %s OR id = %s LIMIT 1;", (code, code))
        if cur.fetchone():
            raise ValueError(f"رمز المستودع ({code}) مستخدم مسبقاً. يرجى اختيار رمز مختلف.")

        cur.execute("""
            INSERT INTO warehouses (id, code, name, location, is_active, created_at, updated_at)
            VALUES (%s, %s, %s, %s, TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            RETURNING *;
        """, (code, code, name, location))
        wh = dict(cur.fetchone())

        from .pg_warehouse_accounts import create_or_link_warehouse_account
        from .pg_audit import get_active_user_context
        resolved_user = clean_str(data.get("user_id") or data.get("created_by")) or get_active_user_context()
        acc_id = create_or_link_warehouse_account(cur, code, name, code, user_id=resolved_user)
        cur.execute("SELECT account_code, account_name FROM chart_of_accounts WHERE id = %s LIMIT 1;", (acc_id,))
        acc_row = cur.fetchone() or {"account_code": "", "account_name": name}
        acc_code, acc_name = acc_row.get("account_code"), acc_row.get("account_name")

    logger.info(f"New warehouse created: {code} | Account: {acc_code}")
    from .ref_cache import invalidate_ref
    invalidate_ref('warehouses:')
    return {
        "success": True, "status": "created",
        "data": {**_clean_wh_dict(wh), "account_id": acc_id, "account_code": acc_code, "account_name": acc_name},
        "message": f"تم إنشاء المستودع [{name}] ({code}) وحساب المخزون [{acc_code}] بنجاح ",
    }


def update_warehouse(payload):
    """تعديل اسم وموقع المستودع ومزامنة شجرة الحسابات تلقائياً"""
    data = payload.get("data") or payload
    wh_id = clean_str(data.get("id") or data.get("code") or "")
    if not wh_id:
        raise ValueError("معرف أو رمز المستودع مطلوب للتعديل")
    name = clean_str(data.get("name") or data.get("warehouse_name") or "")
    if not name:
        raise ValueError("اسم المستودع مطلوب ولا يمكن أن يكون فارغاً")
    location = clean_str(data.get("location") or "")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, code, name FROM warehouses WHERE id = %s OR code = %s LIMIT 1 FOR UPDATE;", (wh_id, wh_id))
        wh = cur.fetchone()
        if not wh:
            raise ValueError(f"لم يتم العثور على المستودع: {wh_id}")

        code = wh["code"]
        cur.execute("""
            UPDATE warehouses SET name = %s, location = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s RETURNING *;
        """, (name, location, wh["id"]))
        updated_wh = dict(cur.fetchone())

        acc_id = updated_wh.get('account_id')
        if not acc_id:
            from .pg_warehouse_accounts import create_or_link_warehouse_account
            create_or_link_warehouse_account(cur, wh["id"], name, code)
        else:
            cur.execute("UPDATE chart_of_accounts SET account_name = %s, account_name_en = %s WHERE id = %s;", (name, f"Inventory - {code}", acc_id))

    logger.info(f"Warehouse updated: {code} | Name: {name}")
    from .ref_cache import invalidate_ref
    invalidate_ref('warehouses:')
    return {
        "success": True, "data": _clean_wh_dict(updated_wh),
        "message": f"تم تحديث بيانات المستودع [{name}] ومزامنة شجرة الحسابات بنجاح ",
    }


def toggle_warehouse_status(payload):
    """تفعيل أو تعطيل المستودع (Soft Delete / Inactive) مع ضمان بقاء مستودع نشط واحد على الأقل"""
    data = payload.get("data") or payload
    wh_id = clean_str(data.get("id") or data.get("code") or "")
    if not wh_id:
        raise ValueError("معرف المستودع مطلوب")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, code, name, is_active FROM warehouses WHERE id = %s OR code = %s LIMIT 1 FOR UPDATE;", (wh_id, wh_id))
        wh = cur.fetchone()
        if not wh:
            raise ValueError(f"لم يتم العثور على المستودع: {wh_id}")

        new_status = not bool(wh["is_active"])
        if not new_status:
            cur.execute("SELECT COUNT(*) AS cnt FROM warehouses WHERE is_active = TRUE AND id <> %s;", (wh["id"],))
            if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
                raise ValueError("لا يمكن تعطيل آخر مستودع نشط في النظام")

        cur.execute("UPDATE warehouses SET is_active = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *;", (new_status, wh["id"]))
        updated_wh = dict(cur.fetchone())

    status_txt = "تنشيط" if new_status else "تعطيل"
    logger.info(f"Warehouse status toggled: {wh['code']} -> {new_status}")
    from .ref_cache import invalidate_ref
    invalidate_ref('warehouses:')
    return {
        "success": True, "data": _clean_wh_dict(updated_wh), "is_active": new_status,
        "message": f"تم {status_txt} المستودع [{wh['name']}] بنجاح",
    }


def delete_warehouse_if_empty(payload):
    """حذف المستودع نهائياً فقط إذا كان خالياً تماماً من أي رصيد أو حركة أو قيد مالي"""
    data = payload.get("data") or payload
    wh_id = clean_str(data.get("id") or data.get("code") or "")
    if not wh_id:
        raise ValueError("معرف المستودع مطلوب")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT id, code, name, account_id FROM warehouses WHERE id = %s OR code = %s LIMIT 1 FOR UPDATE;", (wh_id, wh_id))
        wh = cur.fetchone()
        if not wh:
            raise ValueError(f"لم يتم العثور على المستودع: {wh_id}")

        code, name, acc_id = wh["code"], wh["name"], wh.get("account_id")

        cur.execute("SELECT COUNT(*) AS cnt FROM warehouses WHERE id <> %s AND is_active = TRUE;", (wh["id"],))
        if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
            raise ValueError("محظور حوكمياً: لا يمكن حذف المستودع النشط الوحيد في النظام")

        cur.execute("SELECT COALESCE(SUM(quantity), 0) AS tot FROM warehouse_stock WHERE warehouse_id = %s;", (wh["id"],))
        tot_stock = to_dec(cur.fetchone()["tot"])
        if tot_stock > DEC_0:
            raise ValueError(f"لا يمكن حذف المستودع [{name}]: يحتوي على رصيد مخزني حالي ({tot_stock} وحدة). يرجى تصفير أو مناقلة الرصيد أولاً.")

        cur.execute("SELECT COUNT(*) AS cnt FROM inventory_transactions WHERE warehouse_id = %s;", (wh["id"],))
        txn_cnt = int(cur.fetchone()["cnt"] or 0)
        if txn_cnt > 0:
            raise ValueError(f"حظر حوكمي: لا يمكن حذف المستودع [{name}] لوجود ({txn_cnt}) حركة مخزنية مسجلة به. يمكنك تعطيله بدلاً من ذلك.")

        if acc_id:
            cur.execute("SELECT COUNT(*) AS cnt FROM journal_entry_lines WHERE account_id = %s;", (acc_id,))
            j_cnt = int(cur.fetchone()["cnt"] or 0)
            if j_cnt > 0:
                raise ValueError(f"حظر مالي حوكمي: حساب المخزون المرتبط بهذا المستودع مسجل عليه ({j_cnt}) قيد محاسبي. لا يمكن حذفه للحفاظ على سلامة الحسابات.")

        cur.execute("DELETE FROM warehouse_stock WHERE warehouse_id = %s;", (wh["id"],))
        cur.execute("DELETE FROM warehouses WHERE id = %s;", (wh["id"],))
        if acc_id:
            cur.execute("DELETE FROM chart_of_accounts WHERE id = %s;", (acc_id,))

    logger.info(f"Empty warehouse safely deleted: {code} | {name}")
    from .ref_cache import invalidate_ref
    invalidate_ref('warehouses:')
    return {"success": True, "message": f"تم حذف المستودع الخالي [{name}] وحسابه المرتبط نهائياً بنجاح "}
