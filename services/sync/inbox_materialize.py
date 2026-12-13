# services/sync/inbox_materialize.py
# Single-Point Local Materializer: Converts Approved Cloud Drafts into Official ERP Records
# Architectural Standards: Strictly <= 220 lines per file (Zero-Float / Decimal)

from decimal import Decimal, InvalidOperation
from services.security.tenant_context import tenant_scope


def _dec_str(val, default: str = '0') -> str:
    if val is None or val == '':
        return default
    try:
        return str(Decimal(str(val).strip()))
    except (InvalidOperation, ValueError):
        return default


def _tag_notes(raw_notes, cloud_ref_id: str) -> str:
    base = str(raw_notes or '').strip()
    tag = f"[cloud_ref:{cloud_ref_id}]"
    return f"{base} {tag}".strip() if tag not in base else base


def _resolve_actor_user_id(cur, reviewed_by: str) -> str:
    from services.pg.pg_user_lookup import lookup_user_id
    return lookup_user_id(cur, reviewed_by, fallback_first=True) or reviewed_by


def _materialize_customer_lead(cur, payload: dict, cloud_ref_id: str, actor_id: str) -> tuple:
    from services.pg.pg_customer_save import add_customer

    name = str(payload.get('customer_name') or payload.get('name') or '').strip()
    phone = str(payload.get('phone') or payload.get('phone_number') or '').strip()
    if not name:
        raise ValueError("اسم العميل مطلوب لاعتماد العميل الوارد من السحابة")
    cust_payload = {
        'name': name,
        'phone': phone,
        'phone_alt': payload.get('phone_alt') or payload.get('alternative_phone') or '',
        'city': payload.get('city') or '',
        'street': payload.get('street') or '',
        'platform': payload.get('platform') or 'cloud_inbox',
        'handle': payload.get('handle') or '',
        'category': payload.get('category') or '',
        'notes': _tag_notes(payload.get('notes'), cloud_ref_id),
        'created_by': actor_id,
    }
    res = add_customer(cust_payload, cur=cur)
    return 'customer', str(res.get('id') or res.get('customer_id'))


def _materialize_studio_measurement(cur, payload: dict, cloud_ref_id: str, actor_id: str) -> tuple:
    from services.pg.pg_measurement_studio import save_measurement_session

    meas_payload = {
        'order_id': payload.get('order_id') or cloud_ref_id,
        'customer_id': payload.get('customer_id'),
        'customer_name': str(payload.get('customer_name') or '').strip() or 'عميل سحابي',
        'preferred_unit': payload.get('preferred_unit') or payload.get('unit') or 'cm',
        'a4_orientation': payload.get('a4_orientation') or 'portrait',
        'a4_corners': payload.get('a4_corners') or [],
        'homography_matrix': payload.get('homography_matrix') or [],
        'measurements_data': payload.get('measurements_data') or payload.get('measurements') or [],
        'diagnostics': payload.get('diagnostics') or {},
        'image_url': payload.get('image_url'),
        'image_storage_path': payload.get('image_storage_path'),
        'status': 'draft',
        'notes': _tag_notes(payload.get('notes'), cloud_ref_id),
        'created_by': actor_id,
    }
    res = save_measurement_session(meas_payload, cur=cur)
    return 'measurement_session', str(res.get('id'))


def _materialize_draft_order(payload: dict, cloud_ref_id: str, tenant_id: str, actor_id: str) -> tuple:
    from services.pg.pg_customer_save import add_customer
    from services.pg.pg_orders_write import add_order

    cust_id = str(payload.get('customer_id') or '').strip() or None
    cust_name = str(payload.get('customer_name') or payload.get('name') or '').strip()
    phone = str(payload.get('phone') or payload.get('phone_number') or '').strip()

    with tenant_scope(tenant_id):
        if not cust_id and cust_name and phone:
            c_res = add_customer({
                'name': cust_name,
                'phone': phone,
                'city': payload.get('city') or '',
                'platform': payload.get('platform') or 'cloud_inbox',
                'notes': _tag_notes(payload.get('notes'), cloud_ref_id),
                'created_by': actor_id,
            })
            cust_id = str(c_res.get('id') or c_res.get('customer_id') or '') or None

        total_str = _dec_str(payload.get('total_amount') or payload.get('total_yer') or payload.get('total'), '0')
        paid_str = _dec_str(payload.get('paid_amount') or payload.get('paid'), '0')
        order_payload = {
            'customer_id': cust_id,
            'customer_name': cust_name,
            'product_id': payload.get('product_id') or payload.get('model_id'),
            'product_name': payload.get('product_name') or payload.get('model_name') or payload.get('dress_type') or 'طلب سحابي',
            'currency': str(payload.get('currency') or 'YER').strip(),
            'total_amount': total_str,
            'subtotal': _dec_str(payload.get('subtotal'), total_str),
            'paid_amount': paid_str,
            'discount': _dec_str(payload.get('discount'), '0'),
            'delivery_fee': _dec_str(payload.get('delivery_fee'), '0'),
            'order_date': payload.get('order_date') or payload.get('date'),
            'delivery_date': payload.get('delivery_date'),
            'dress_color': payload.get('dress_color') or payload.get('color') or '',
            'size_code': payload.get('size_code') or payload.get('age_tier') or '',
            'item_mode': payload.get('item_mode') or 'CUSTOM_BESPOKE',
            'production_status': 'Pending',
            'is_pos': False,
            'notes': _tag_notes(payload.get('notes'), cloud_ref_id),
            'created_by': actor_id,
        }
        res = add_order(order_payload)
    return 'order', str(res.get('order_no') or res.get('id'))


def materialize_inbox_record(cur, item: dict, tenant_id: str, reviewed_by: str = 'admin') -> tuple:
    """Materializes a cloud inbox draft into its official local ERP table without ID collisions."""
    rec_type = str(item.get('record_type') or '').strip().lower()
    cloud_ref = str(item.get('cloud_ref_id') or '').strip()
    payload = item.get('payload_json') if isinstance(item.get('payload_json'), dict) else {}
    actor_id = _resolve_actor_user_id(cur, reviewed_by)
    if rec_type == 'customer_lead':
        return _materialize_customer_lead(cur, payload, cloud_ref, actor_id)
    if rec_type == 'studio_measurement':
        return _materialize_studio_measurement(cur, payload, cloud_ref, actor_id)
    if rec_type == 'draft_order':
        return _materialize_draft_order(payload, cloud_ref, tenant_id, actor_id)
    raise ValueError(f"Unsupported inbox record_type for materialization: {rec_type}")