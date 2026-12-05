# services/pg/pg_customer_meta.py
# Dynamic reference metadata & live single-customer hydration for the Central Customer Portal

import json
from .db_pool import get_db_cursor, clean_str
from .pg_customers import get_customers

_SEGMENT_LABELS = {
    'GIRLS_DRESS': 'فساتين بنات',
    'WOMEN_APPAREL': 'ملابس نسائية',
    'SCHOOL_UNIFORM': 'زي مدرسي',
}

_DELIVERY_MODES = [
    {'code': 'DIRECT_TO_COURIER', 'label': 'للموصل عند الباب', 'sublabel': '(مباشرة)'},
    {'code': 'PREPAID_VIA_ATELIER', 'label': 'محصلة للمتجر بحوالة', 'sublabel': '(مسبقاً)'},
]


def _merge_unique(primary, extras):
    seen = set()
    out = []
    for item in list(primary or []) + list(extras or []):
        val = clean_str(item)
        if val and val not in seen:
            seen.add(val)
            out.append(val)
    return out


def get_customer_portal_metadata():
    """جلب كافة القوائم المرجعية للعميل والمقاسات والمالية والمخزون في جولة استعلام واحدة"""
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT code, symbol, exchange_rate, is_base FROM currencies ORDER BY is_base DESC, code ASC
                ) t), '[]'::json) AS currencies,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT id, account_code, account_name, account_category, currency, is_postable, is_active
                    FROM chart_of_accounts
                    WHERE is_postable = TRUE AND is_active = TRUE
                      AND (account_category IN ('Cash', 'Banks') OR account_code LIKE '101%' OR account_code LIKE '102%')
                    ORDER BY account_code ASC
                ) t), '[]'::json) AS accounts,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT id, segment_code, segment_name_ar, size_label, chest_cm, waist_cm, hip_cm,
                           dress_length_cm, shoulder_cm, sleeve_cm
                    FROM public.standard_size_matrices
                    WHERE COALESCE(is_active, TRUE) = TRUE
                    ORDER BY segment_code ASC, sort_order ASC, id ASC
                ) t), '[]'::json) AS size_matrices,
                COALESCE((SELECT json_agg(category ORDER BY category ASC) FROM (
                    SELECT DISTINCT category FROM customers WHERE NULLIF(TRIM(category), '') IS NOT NULL
                ) t), '[]'::json) AS db_cats,
                COALESCE((SELECT json_agg(platform ORDER BY platform ASC) FROM (
                    SELECT DISTINCT platform FROM customers WHERE NULLIF(TRIM(platform), '') IS NOT NULL
                ) t), '[]'::json) AS db_plats,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT id, name, category, quantity, unit FROM inventory ORDER BY name ASC
                ) t), '[]'::json) AS inventory_summary,
                COALESCE((SELECT json_agg(t) FROM (
                    SELECT key, value FROM system_settings
                    WHERE key IN ('crm_categories', 'crm_platforms', 'crm_payment_methods', 'crm_comfort_options')
                ) t), '[]'::json) AS settings_rows;
        """)
        payload = cur.fetchone() or {}

    currencies = [
        {
            'code': r['code'],
            'symbol': r.get('symbol') or r['code'],
            'exchange_rate': float(r.get('exchange_rate') or 1.0),
            'is_base': bool(r.get('is_base')),
        }
        for r in (payload.get('currencies') or [])
    ]
    accounts = list(payload.get('accounts') or [])

    size_matrices = []
    seg_label_map = dict(_SEGMENT_LABELS)
    for r in (payload.get('size_matrices') or []):
        row = dict(r)
        for k in ('chest_cm', 'waist_cm', 'hip_cm', 'dress_length_cm', 'shoulder_cm', 'sleeve_cm'):
            if row.get(k) is not None:
                row[k] = float(row[k])
        if row.get('segment_code') and row.get('segment_name_ar'):
            seg_label_map[row['segment_code']] = row['segment_name_ar']
        size_matrices.append(row)

    seg_codes = _merge_unique([r.get('segment_code') for r in size_matrices], list(_SEGMENT_LABELS.keys()))
    segments = [{'code': c, 'label': seg_label_map.get(c, c)} for c in seg_codes]

    inventory_summary = [
        {
            'id': r['id'],
            'name': r['name'],
            'category': r.get('category') or '',
            'quantity': float(r.get('quantity') or 0),
            'unit': r.get('unit') or 'متر',
        }
        for r in (payload.get('inventory_summary') or [])
    ]

    settings_map = {r['key']: r.get('value') for r in (payload.get('settings_rows') or []) if r.get('key')}

    def _split_setting(key, defaults):
        raw = settings_map.get(key)
        if isinstance(raw, list):
            return _merge_unique(raw, defaults)
        if isinstance(raw, str) and raw.strip():
            if raw.strip().startswith('['):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return _merge_unique(parsed, defaults)
                except Exception:
                    pass
            return _merge_unique([s.strip() for s in raw.split(',')], defaults)
        return list(defaults)

    categories = _merge_unique(payload.get('db_cats'), _split_setting('crm_categories', ['جديد', 'دائم', 'VIP']))
    platforms = _merge_unique(
        payload.get('db_plats'),
        _split_setting('crm_platforms', [
            'واتساب (WhatsApp)', 'انستغرام (Instagram)', 'فيسبوك (Facebook)',
            'تيك توك (TikTok)', 'سناب شات (Snapchat)', 'مباشر / زيارة المعرض',
        ]),
    )
    payment_methods = _split_setting('crm_payment_methods', ['نقد (كاش)', 'حوالة بنكية', 'آجل (على الحساب)', 'تحويل إلكتروني'])
    comfort_options = _split_setting('crm_comfort_options', ['حساسية من التل', 'بطانة قطن ناعم', 'فتحة سحاب مخفي', 'كشكشة مضاعفة'])

    return {
        'currencies': currencies, 'accounts': accounts, 'segments': segments,
        'size_matrices': size_matrices, 'categories': categories, 'platforms': platforms,
        'payment_methods': payment_methods, 'delivery_modes': _DELIVERY_MODES,
        'comfort_options': comfort_options, 'inventory_summary': inventory_summary,
    }


def get_customer_by_id(customer_id):
    """جلب بيانات عميل واحد حية من قاعدة البيانات لوضع التعديل في البوابة المركزية"""
    cid = clean_str(customer_id)
    if not cid:
        return None
    for c in get_customers():
        if clean_str(c.get('id')) == cid or clean_str(c.get('customer_id')) == cid:
            return c
    return None
