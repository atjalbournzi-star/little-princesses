# services/pg/pg_factory_watchdog.py
# Atelier Watchdog alerts & Barcode Scan-to-Deliver delegated to SSOT deliver_and_settle_order

import logging
from .db_pool import get_db_cursor, clean_num, clean_str
from .pg_factory_delivery import deliver_and_settle_order

logger = logging.getLogger("LittlePrincesses_PG_FactoryWatchdog")

_CLOSED_STATUSES = ['completed', 'cancelled', 'delivered', 'returned', 'تم التسليم ', 'تم التسليم', 'مكتمل', 'ملغي', 'ملغى']
_CLOSED_STATUSES_SQL = "('completed', 'cancelled', 'delivered', 'returned', 'تم التسليم ', 'تم التسليم', 'مكتمل', 'ملغي', 'ملغى')"


def get_atelier_watchdog(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT o.id, o.order_no, o.delivery_date, o.order_date, o.status, o.production_status,
                   o.total_amount, o.paid_amount, o.remaining_amount, o.currency,
                   COALESCE(c.name, '') as customer_name,
                   COALESCE(c.phone, '') as customer_phone,
                   COALESCE(ch.child_name, 'الأميرة') as child_name,
                   COALESCE(p.model_name, 'موديل راقي') as product_name,
                   po.stage as factory_stage,
                   po.progress as factory_progress,
                   (o.delivery_date - CURRENT_DATE) as days_remaining
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            LEFT JOIN children ch ON o.child_id = ch.id
            LEFT JOIN products p ON o.product_id = p.id
            LEFT JOIN production_orders po ON po.order_id = o.id
            WHERE o.delivery_date IS NOT NULL
              AND o.delivery_date <= CURRENT_DATE + INTERVAL '2 days'
              AND NOT (LOWER(TRIM(COALESCE(o.status, ''))) = ANY(%s))
              AND NOT (LOWER(TRIM(COALESCE(o.production_status, ''))) = ANY(%s))
              AND COALESCE(o.status, '') NOT ILIKE %s
              AND COALESCE(o.production_status, '') NOT ILIKE %s
            ORDER BY o.delivery_date ASC
            LIMIT 25;
        """, (_CLOSED_STATUSES, _CLOSED_STATUSES, '%تم التسليم%', '%تم التسليم%'))
        urgent_list = []
        for r in cur.fetchall():
            d = dict(r)
            for fld in ('delivery_date', 'order_date'):
                if d.get(fld):
                    d[fld] = str(d[fld])
            d['is_overdue'] = (d.get('days_remaining') is not None and d['days_remaining'] < 0)
            d['is_today'] = (d.get('days_remaining') == 0)
            urgent_list.append(d)

        cur.execute("""
            SELECT o.id, o.order_no, o.delivery_date, o.notes,
                   COALESCE(c.name, '') as customer_name,
                   COALESCE(c.phone, '') as customer_phone,
                   COALESCE(ch.child_name, 'الأميرة') as child_name,
                   COALESCE(p.model_name, 'فستان ملكي') as product_name,
                   po.stage as factory_stage
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            LEFT JOIN children ch ON o.child_id = ch.id
            LEFT JOIN products p ON o.product_id = p.id
            LEFT JOIN production_orders po ON po.order_id = o.id
            WHERE (o.delivery_date = CURRENT_DATE OR o.notes LIKE %s)
              AND NOT (LOWER(TRIM(COALESCE(o.status, ''))) = ANY(%s))
              AND NOT (LOWER(TRIM(COALESCE(o.production_status, ''))) = ANY(%s))
            ORDER BY o.delivery_date ASC
            LIMIT 15;
        """, ('%تم تأكيد موعد البروفة%', _CLOSED_STATUSES, _CLOSED_STATUSES))
        fittings_list = []
        for r in cur.fetchall():
            d = dict(r)
            if d.get('delivery_date'):
                d['delivery_date'] = str(d['delivery_date'])
            fittings_list.append(d)

        cur.execute("""
            SELECT * FROM fitting_alterations
            WHERE LOWER(TRIM(COALESCE(status, ''))) IN ('pending', 'in_progress')
            ORDER BY created_at DESC
            LIMIT 10;
        """)
        alt_list = []
        for r in cur.fetchall():
            d = dict(r)
            for fld in ('ticket_date', 'created_at', 'updated_at'):
                if d.get(fld):
                    d[fld] = str(d[fld])
            alt_list.append(d)

    overdue_count = sum(1 for x in urgent_list if x.get('is_overdue'))
    today_due_count = sum(1 for x in urgent_list if x.get('is_today'))

    return {
        "status": "Healthy" if overdue_count == 0 else "Critical",
        "overdue_count": overdue_count,
        "today_due_count": today_due_count,
        "urgent_count": len(urgent_list),
        "fittings_today_count": len(fittings_list),
        "active_alterations_count": len(alt_list),
        "urgent_deliveries": urgent_list,
        "fittings_today": fittings_list,
        "active_alterations": alt_list,
    }


def scan_to_deliver_order(payload):
    """Delegates barcode scan-to-deliver to SSOT deliver_and_settle_order so GL, RV, COGS & CMT custody stay atomic."""
    data = payload.get('data') or payload
    order_target = clean_str(data.get('barcode') or data.get('order_no') or data.get('order_id') or data.get('id'))
    if not order_target:
        return {"success": False, "error": "رمز الباركود أو رقم الطلب مطلوب"}

    deliv_payload = dict(data)
    deliv_payload['order_id'] = order_target
    deliv_payload['notes'] = clean_str(data.get('notes')) or 'تم التسليم بالمعرض بمسح الباركود'
    collect_payment = bool(data.get('collect_payment', True))
    if not collect_payment:
        deliv_payload['amount_collected'] = 0
    elif clean_num(data.get('amount_collected') or 0) <= 0:
        deliv_payload.pop('amount_collected', None)
        deliv_payload.pop('amount', None)

    res = deliver_and_settle_order(deliv_payload)
    if not res.get('success'):
        return res

    real_oid = (res.get('data') or {}).get('order_id') or order_target
    res_ord = None
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM orders WHERE id = %s LIMIT 1;", (real_oid,))
        row = cur.fetchone()
        if row:
            res_ord = dict(row)
            for fld in ('order_date', 'delivery_date', 'created_at', 'updated_at'):
                if res_ord.get(fld):
                    res_ord[fld] = str(res_ord[fld])

    return {
        "success": True,
        "order": res_ord or res.get('data'),
        "data": res.get('data'),
        "message": res.get('message'),
    }
