# services/pg/pg_customer_save.py
# Customer creation, profile updating, measurements and integrated financial settlement

import time
import json
from .db_pool import get_db_cursor, clean_str, clean_num, generate_id, logger, today_str, generate_sequential_order_no
from .pg_receipt_sync import sync_advance_receipt
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, flush_audit_events, get_active_user_context
from .pg_customer_financials import save_customer_financials as _save_customer_financials
from .pg_customer_measurements import save_meas_and_children as _save_meas_and_children
from services.security.input_validator import validate_phone, canonical_phone_key
from .optimistic_lock import assert_optimistic_lock, preserve_partial_str


from .pg_user_lookup import lookup_user_id


def _resolve_user_id(cur, user_val):
    return lookup_user_id(cur, user_val, fallback_first=True) if user_val else None

def _clean_date(date_val):
    if not date_val: return None
    s = str(date_val).strip()
    for i, d in enumerate('٠١٢٣٤٥٦٧٨٩'): s = s.replace(d, str(i))
    for i, d in enumerate('۰۱۲۳۴۵۶۷۸۹'): s = s.replace(d, str(i))
    import re
    m = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', s)
    return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else None


def add_customer(payload, cur=None):
    data = payload.get('data') or payload
    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')
    resolved_user = raw_uid or get_active_user_context('admin')

    cust_id, name, phone = clean_str(data.get('id') or data.get('customer_id')), clean_str(data.get('name') or data.get('customer_name') or ''), validate_phone(clean_str(data.get('phone') or data.get('phone_number') or ''), required=True)
    phone_alt = validate_phone(clean_str(data.get('phone_alt') or data.get('alternative_phone')), required=False) or None
    platform, handle, category = clean_str(data.get('platform') or ''), clean_str(data.get('handle') or ''), clean_str(data.get('category') or '')
    city, street, notes = clean_str(data.get('city') or ''), clean_str(data.get('street') or ''), clean_str(data.get('notes') or '')
    children_cnt, reg_date = int(clean_num(data.get('children_count') or 0)), _clean_date(data.get('reg_date') or data.get('created_at'))

    def _execute(c):
        c._audit_buffer = []
        valid_user_id = _resolve_user_id(c, resolved_user)
        existing_c = None
        if cust_id and not cust_id.startswith('CUST-NEW'):
            c.execute("SELECT id, name, phone, phone_alt, platform, handle, category, city, street, notes, updated_at FROM customers WHERE id = %s LIMIT 1 FOR UPDATE;", (cust_id,))
            existing_c = c.fetchone()
        phone_key = canonical_phone_key(phone)
        phone_hit = None
        if phone_key:
            c.execute("SELECT id, name, phone, phone_alt, platform, handle, category, city, street, notes, updated_at FROM customers WHERE phone = %s LIMIT 1 FOR UPDATE;", (phone,))
            phone_hit = c.fetchone()
            if not phone_hit:
                c.execute("SELECT id, name, phone FROM customers WHERE phone IS NOT NULL AND phone != '';")
                phone_hit = next((r for r in (c.fetchall() or []) if canonical_phone_key(r.get('phone')) == phone_key), None)
        if existing_c:
            if phone_hit and phone_hit['id'] != existing_c['id']:
                raise ValueError(f"تعارض بيانات: رقم الهاتف ({phone}) مسجل مسبقاً للعميل ({phone_hit['name']})")
        elif phone_hit:
            is_explicit_new = bool(data.get('isNew') or data.get('is_new') or data.get('reject_duplicate_phone') or (cust_id and cust_id.startswith('CUST-NEW')))
            if is_explicit_new or clean_str(phone_hit.get('name')).lower() != name.lower():
                raise ValueError(f"تعارض بيانات: رقم الهاتف ({phone}) مسجل مسبقاً للعميل ({phone_hit['name']})")
            existing_c = phone_hit

        assert_optimistic_lock(existing_c, data, 'بيانات العميل')
        eff_phone_alt = phone_alt if ('phone_alt' in data or 'alternative_phone' in data) else (existing_c.get('phone_alt') if existing_c else None)
        eff_platform = preserve_partial_str(data, ('platform',), existing_c, 'platform', clean_str)
        eff_handle = preserve_partial_str(data, ('handle',), existing_c, 'handle', clean_str)
        eff_category = preserve_partial_str(data, ('category',), existing_c, 'category', clean_str)
        eff_city = preserve_partial_str(data, ('city',), existing_c, 'city', clean_str)
        eff_street = preserve_partial_str(data, ('street',), existing_c, 'street', clean_str)
        eff_notes = preserve_partial_str(data, ('notes',), existing_c, 'notes', clean_str)
        final_cid = existing_c['id'] if existing_c else get_next_sequence_number(c, 'CUST', fallback_prefix='CUST-')

        c.execute("""
            INSERT INTO customers (
                id, name, phone, phone_alt, platform, handle, category, city, street,
                children_count, notes, status, created_by, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Active', %s,
                COALESCE(%s::timestamptz, CURRENT_TIMESTAMP), CURRENT_TIMESTAMP
            )
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name, phone = EXCLUDED.phone, phone_alt = EXCLUDED.phone_alt,
                platform = EXCLUDED.platform, handle = EXCLUDED.handle, category = EXCLUDED.category,
                city = EXCLUDED.city, street = EXCLUDED.street, children_count = EXCLUDED.children_count,
                notes = EXCLUDED.notes, created_by = COALESCE(customers.created_by, EXCLUDED.created_by),
                created_at = COALESCE(%s::timestamptz, customers.created_at), updated_at = CURRENT_TIMESTAMP
            RETURNING *;
        """, (final_cid, name, phone, eff_phone_alt, eff_platform, eff_handle, eff_category, eff_city, eff_street, children_cnt, eff_notes, valid_user_id, reg_date, reg_date))
        res = dict(c.fetchone())
        res['customer_name'] = res.get('name')

        if eff_platform or eff_handle or phone:
            c.execute("SELECT to_regclass('public.customer_platform_mappings') AS tbl;")
            if (c.fetchone() or {}).get('tbl'):
                safe_platform, safe_handle, safe_phone = eff_platform or '', eff_handle or phone or '', phone or ''
                c.execute("SELECT mapping_id FROM customer_platform_mappings WHERE customer_id = %s LIMIT 1;", (final_cid,))
                ex_map = c.fetchone()
                if ex_map:
                    c.execute("UPDATE customer_platform_mappings SET platform = COALESCE(NULLIF(%s, ''), platform), platform_user_id = COALESCE(NULLIF(%s, ''), platform_user_id), whatsapp_phone_reference = COALESCE(NULLIF(%s, ''), whatsapp_phone_reference) WHERE mapping_id = %s;", (safe_platform, safe_handle, safe_phone, ex_map['mapping_id']))
                elif safe_platform:
                    c.execute("INSERT INTO customer_platform_mappings (customer_id, platform, platform_user_id, whatsapp_phone_reference) VALUES (%s, %s, %s, %s);", (final_cid, safe_platform, safe_handle, safe_phone))

        meas_list = data.get('measurements') or []
        ch_list = data.get('children') or []
        saved_children, saved_meas = _save_meas_and_children(c, final_cid, meas_list, children_list=ch_list, user_id=valid_user_id or resolved_user)
        c.execute("UPDATE customers SET children_count = (SELECT COUNT(*) FROM children WHERE customer_id = customers.id AND status != 'Deleted') WHERE id = %s;", (final_cid,))
        total_sales, deposit, remaining, pay_method, order_no, del_fee, total_ord_amt, del_mode, receipt_voucher, production_order_nos = _save_customer_financials(c, final_cid, name, data, meas_list, is_existing=bool(existing_c))

        if not saved_children and existing_c:
            c.execute("SELECT id, customer_id, child_name, gender, age, notes, status FROM children WHERE customer_id = %s AND status != 'Deleted' ORDER BY created_at ASC;", (final_cid,))
            saved_children = [dict(ch) for ch in c.fetchall()]
        if not saved_meas and existing_c:
            c.execute("SELECT * FROM measurements WHERE customer_id = %s ORDER BY created_at DESC;", (final_cid,))
            saved_meas = [dict(m) for m in c.fetchall()]
            for m in saved_meas:
                for k in ('created_at', 'updated_at', 'date', 'measurement_date'):
                    if m.get(k): m[k] = str(m[k])

        log_audit_event(entity_type='customers', entity_id=final_cid, action='UPDATE' if existing_c else 'INSERT',
                        new_values={'id': final_cid, 'name': name, 'phone': phone, 'city': city},
                        user_id=valid_user_id or resolved_user, document_no=final_cid, details=f"حفظ بيانات عميل {name} ({final_cid})", cur=c)
        flush_audit_events(c)

        v_id = receipt_voucher.get('id') if isinstance(receipt_voucher, dict) else None
        v_no = (receipt_voucher.get('payment_no') or v_id) if isinstance(receipt_voucher, dict) else None
        first_po = production_order_nos[0] if production_order_nos else None
        c.execute("SELECT COALESCE(current_balance, 0) AS bal FROM customers WHERE id = %s;", (final_cid,))
        db_bal = float((c.fetchone() or {}).get('bal') or 0.0)
        res.update({
            'id': final_cid, 'customer_id': final_cid, 'current_balance': db_bal, 'total_sales': float(total_sales),
            'subtotal': float(total_sales), 'total_order_amount': float(total_ord_amt), 'total_paid': float(deposit),
            'deposit': float(deposit), 'delivery_fee': float(del_fee), 'delivery_payment_mode': del_mode, 'remaining': float(remaining),
            'order_id': order_no, 'order_no': order_no, 'latest_order_no': order_no,
            'production_order_id': first_po, 'production_order_no': first_po, 'production_orders': production_order_nos or [],
            'voucher_id': v_id, 'voucher_no': v_no, 'latest_voucher_no': v_no, 'receipt_voucher': receipt_voucher,
            'child_id': saved_children[0]['id'] if saved_children else None,
            'child_name': saved_children[0]['child_name'] if saved_children else '',
            'reg_date': reg_date or (str(res.get('created_at', ''))[:10] if res.get('created_at') else today_str()),
            'measurements': saved_meas if saved_meas else meas_list, 'children': saved_children,
            'ledger': {'total_sales': float(total_sales), 'subtotal': float(total_sales), 'total_paid': float(deposit), 'deposit': float(deposit), 'delivery': float(del_fee), 'delivery_fee': float(del_fee), 'delivery_payment_mode': del_mode, 'total_order_amount': float(total_ord_amt), 'remaining': float(remaining), 'pay_method': pay_method, 'latest_voucher_no': v_no, 'voucher_id': v_id}
        })
        for k in ('created_at', 'updated_at'): (res.get(k) and res.update({k: str(res[k])}))
        return res

    if cur is not None:
        return _execute(cur)
    with get_db_cursor(commit=True) as auto_cur:
        return _execute(auto_cur)
