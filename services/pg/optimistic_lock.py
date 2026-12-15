# services/pg/optimistic_lock.py
# Optimistic Concurrency Control (updated_at -> 409), Partial-Update Preservation & Safe PO Delete Guard
# Architectural Standards: Strictly <= 220 lines per file

from datetime import datetime, timezone
from .decimal_math import DEC_0, to_dec
from .pg_audit import log_audit_event, get_active_user_context
from services.security.error_translator import OptimisticLockError, WorkflowGuardError


def _parse_ts_utc(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.astimezone(timezone.utc) if val.tzinfo else val.replace(tzinfo=timezone.utc)
    s = str(val).strip()
    if not s or len(s) <= 10:
        return None
    try:
        if s.endswith('Z'):
            s = s[:-1] + '+00:00'
        dt = datetime.fromisoformat(s.replace(' ', 'T'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def assert_optimistic_lock(existing_row, payload_data, entity_label='السجل'):
    """Blocks silent Lost Updates by rejecting stale expected_updated_at tokens with HTTP 409."""
    if not existing_row or not isinstance(payload_data, dict):
        return
    expected_raw = payload_data.get('expected_updated_at') or payload_data.get('if_unmodified_since')
    if not expected_raw:
        return
    db_dt = _parse_ts_utc(existing_row.get('updated_at'))
    exp_dt = _parse_ts_utc(expected_raw)
    if db_dt is None or exp_dt is None:
        return
    if abs((db_dt - exp_dt).total_seconds()) > 0.001:
        raise OptimisticLockError(
            f"تعارض تحديث متزامن: تم تعديل {entity_label} من مستخدم آخر بعد فتحه، يرجى تحديث الصفحة ومراجعة البيانات قبل الحفظ."
        )


def preserve_partial_str(data, keys, existing_row, db_col, cleaner):
    """Distinguishes omitted keys (preserve DB value) from explicit empty strings (clear value)."""
    if isinstance(data, dict) and any(k in data for k in keys):
        for k in keys:
            if k in data:
                return cleaner(data.get(k) or '')
    if existing_row and existing_row.get(db_col) is not None:
        return cleaner(existing_row.get(db_col))
    return ''


def safe_delete_factory_order(cur, po_id):
    """IFRS-safe guard for production order deletion: blocks deleting WIP/delivered/commissioned orders."""
    cur.execute("""
        SELECT id, production_order_no, order_id, status, stage, stock_received,
               COALESCE(wip_material_cost, 0) AS wip_mat,
               COALESCE(wip_labor_cost, 0) AS wip_lab,
               COALESCE(wip_overhead_cost, 0) AS wip_ovh
        FROM production_orders
        WHERE id=%s OR production_order_no=%s OR order_id=%s OR id='PRD-'||%s OR production_order_no='PO-'||%s
        LIMIT 1 FOR UPDATE;
    """, (po_id, po_id, po_id, po_id, po_id))
    po = cur.fetchone()
    if not po:
        return {"success": False, "error": f"أمر التشغيل غير موجود: {po_id}"}
    st = str(po.get('status') or '').lower()
    stg = str(po.get('stage') or '')
    if st in ('completed', 'delivered') or 'تسليم' in stg or bool(po.get('stock_received')):
        raise WorkflowGuardError("محظور تشغيلياً (IFRS): لا يمكن حذف أمر تشغيل مكتمل أو مسلّم أو تم توريده للمخزون.")
    if to_dec(po.get('wip_mat')) > DEC_0 or to_dec(po.get('wip_lab')) > DEC_0 or to_dec(po.get('wip_ovh')) > DEC_0:
        raise WorkflowGuardError("محظور محاسبياً (IFRS): لا يمكن حذف أمر تشغيل عليه تكاليف قيد التشغيل (WIP) أو خامات منصرفة.")
    pid, pno, oid = po['id'], po.get('production_order_no') or po['id'], po.get('order_id')
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM tailor_commissions WHERE (production_order_id=%s OR order_no=%s) AND status IN ('Approved', 'Paid');",
        (pid, pno),
    )
    if int((cur.fetchone() or {}).get('cnt') or 0) > 0:
        raise WorkflowGuardError("محظور مالياً: لا يمكن حذف أمر تشغيل له عمولات خياطين معتمدة أو مصروفة.")
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM piece_rate_logs WHERE production_order_id=%s AND payment_status IN ('Accrued', 'Paid');",
        (pid,),
    )
    if int((cur.fetchone() or {}).get('cnt') or 0) > 0:
        raise WorkflowGuardError("محظور مالياً: لا يمكن حذف أمر تشغيل له أجور قطع مستحقة أو مدفوعة.")
    if oid:
        cur.execute("SELECT status, production_status FROM orders WHERE id=%s LIMIT 1;", (oid,))
        ord_r = cur.fetchone()
        if ord_r and ('deliver' in str(ord_r.get('status') or '').lower() or 'deliver' in str(ord_r.get('production_status') or '').lower()):
            raise WorkflowGuardError("محظور تشغيلياً: لا يمكن حذف أمر تشغيل مرتبط بطلب تم تسليمه.")
    cur.execute("DELETE FROM tailor_commissions WHERE (production_order_id=%s OR order_no=%s) AND status NOT IN ('Approved', 'Paid');", (pid, pno))
    cur.execute("DELETE FROM production_orders WHERE id=%s;", (pid,))
    log_audit_event(
        'production_orders', pid, 'DELETE', old_values=dict(po),
        user_id=get_active_user_context('admin'), document_no=pno,
        details=f"حذف أمر التشغيل المسودة {pno}", cur=cur
    )
    return {"success": True, "deleted": True, "id": pid, "message": f"تم حذف أمر التشغيل {pno} بنجاح"}
