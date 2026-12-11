# services/pg/pg_production_measurements.py
# Atomic Production Order Measurements Sync Repository & Canonical Studio Spec Contract

from contextlib import nullcontext
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from .db_pool import get_db_cursor
from .pg_audit import log_audit_event

_CANONICAL_ALIASES = {
    'dress_length': ('dress_length', 'dress_len', 'total_length', 'length', 'طول الفستان', 'الطول الكلي'),
    'chest': ('chest', 'chest_circ', 'bust', 'الصدر', 'محيط الصدر'),
    'waist': ('waist', 'waist_circ', 'الخصر', 'محيط الخصر'),
    'shoulder': ('shoulder', 'shoulder_w', 'shoulder_width', 'الكتف', 'عرض الكتف'),
    'sleeve_length': ('sleeve_length', 'sleeve_len', 'sleeve', 'طول الكم', 'الكم'),
    'arm_hole': ('arm_hole', 'armpit_circ', 'armhole', 'armpit', 'حفرة الإبط', 'الإبط', 'الابط'),
    'neck': ('neck', 'neck_circ', 'neckline', 'الرقبة', 'محيط الرقبة'),
}


def _to_pos_decimal(val):
    if val is None or isinstance(val, bool):
        return None
    try:
        d = Decimal(str(val).strip())
        if not d.is_finite() or d <= 0:
            return None
        return d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return None


def _normalize_unit_label(raw_unit) -> str:
    u = str(raw_unit or '').strip().lower()
    if any(k in u for k in ('إنش', 'انش', 'بوص', 'inch', '"')) or u == 'in':
        return 'إنش'
    return 'سم'


def _extract_line_value(line: dict, unit_label: str):
    if unit_label == 'إنش':
        for key in ('finalInch', 'valueInch', 'inch', 'value'):
            val = _to_pos_decimal(line.get(key))
            if val is not None:
                return str(val)
    for key in ('finalCm', 'garmentCm', 'rawCm', 'valueCm', 'value'):
        val = _to_pos_decimal(line.get(key))
        if val is not None:
            conv = (val / Decimal('2.54')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if (unit_label == 'إنش' and key != 'value') else val
            return str(conv)
    mm = _to_pos_decimal(line.get('finalMm') or line.get('garmentMm') or line.get('rawMm'))
    if mm is not None:
        div = Decimal('25.4') if unit_label == 'إنش' else Decimal('10')
        return str((mm / div).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
    return None


def _match_canonical_field(line: dict):
    tokens = [
        str(line.get('id') or '').strip().lower(),
        str(line.get('key') or '').strip().lower(),
        str(line.get('shortName') or '').strip().lower(),
        str(line.get('nameAr') or '').strip().lower(),
    ]
    for canon, aliases in _CANONICAL_ALIASES.items():
        if any(t and (t == a or a in t) for t in tokens for a in aliases):
            return canon
    return None


def build_canonical_studio_spec(measurements_data, session_id: str = '', preferred_unit: str = None) -> dict:
    """Normalizes studio lines or dict into a canonical object containing studio_lines + standard fields."""
    raw = measurements_data
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            raw = []

    base_dict = raw if isinstance(raw, dict) else {}
    lines = base_dict.get('studio_lines') if isinstance(base_dict.get('studio_lines'), list) else (raw if isinstance(raw, list) else [])

    detected_unit = preferred_unit or base_dict.get('unit') or base_dict.get('preferred_unit')
    if not detected_unit:
        for item in lines:
            if isinstance(item, dict) and item.get('unit'):
                detected_unit = item.get('unit')
                break
    unit_label = _normalize_unit_label(detected_unit)

    spec = {
        'schema_version': '4.0.0',
        'source': 'measurement_studio',
        'session_id': str(session_id or base_dict.get('session_id') or '').strip(),
        'unit': unit_label,
        'studio_lines': lines,
    }
    for canon, aliases in _CANONICAL_ALIASES.items():
        for alias in aliases:
            val = _to_pos_decimal(base_dict.get(alias))
            if val is not None:
                spec[canon] = str(val)
                break

    for item in lines:
        if not isinstance(item, dict) or item.get('visible') is False:
            continue
        canon = _match_canonical_field(item)
        if canon and canon not in spec:
            val = _extract_line_value(item, unit_label)
            if val is not None:
                spec[canon] = val
    return spec


def merge_studio_measurements(meas_dict: dict, raw_spec) -> dict:
    """Fills missing standard fields in meas_dict from approved production_orders.measurements_spec."""
    merged = dict(meas_dict or {})
    if not raw_spec:
        return merged
    spec = build_canonical_studio_spec(raw_spec)
    has_studio_vals = any(spec.get(k) is not None for k in _CANONICAL_ALIASES) or bool(spec.get('studio_lines'))
    if not has_studio_vals:
        return merged

    for canon in _CANONICAL_ALIASES:
        cur_val = merged.get(canon)
        if (cur_val is None or str(cur_val).strip() in ('', '0', '0.0', 'None')) and spec.get(canon) is not None:
            merged[canon] = spec[canon]
    if not merged.get('unit') and spec.get('unit'):
        merged['unit'] = spec['unit']
    if spec.get('studio_lines'):
        merged['studio_lines'] = spec['studio_lines']
    if spec.get('session_id'):
        merged['studio_session_id'] = spec['session_id']
    merged.setdefault('source', 'measurement_studio')
    return merged


def sync_production_measurements_pg(
    order_id,
    session_id,
    measurements_data,
    *,
    actor_id,
    correlation_id,
    idem_key,
    source_service=None,
    cur=None,
):
    """Persists approved canonical measurement-studio specs into public.production_orders and logs audit."""
    clean_oid = str(order_id or '').strip()
    canonical_spec = build_canonical_studio_spec(measurements_data, session_id=str(session_id or ''))
    spec_json = json.dumps(canonical_spec, ensure_ascii=False)
    ctx = nullcontext(cur) if cur is not None else get_db_cursor(commit=True)
    with ctx as c:
        c.execute(
            """
            UPDATE public.production_orders po
            SET measurements_spec = %s::jsonb, updated_at = CURRENT_TIMESTAMP
            WHERE po.order_id = %s
               OR po.id::text = %s
               OR po.production_order_no = %s
               OR po.production_order_no = 'PO-' || %s
               OR po.production_order_no = 'PROD-ORD-' || %s
               OR po.order_id IN (
                   SELECT o.id FROM public.orders o
                   WHERE o.id = %s OR o.order_no = %s OR o.order_no = 'ORD-' || %s
               )
            RETURNING po.id, po.order_id, po.production_order_no, po.measurements_spec, po.updated_at;
            """,
            (spec_json, clean_oid, clean_oid, clean_oid, clean_oid, clean_oid, clean_oid, clean_oid, clean_oid),
        )
        updated_rows = [dict(r) for r in (c.fetchall() or [])]
        log_audit_event(
            'PRODUCTION_ORDER_MEASUREMENTS',
            clean_oid or session_id,
            'MEASUREMENTS_SYNC',
            user_id=actor_id,
            new_values={
                'session_id': session_id,
                'updated_count': len(updated_rows),
                'correlation_id': correlation_id,
                'idempotency_key': idem_key,
                'source_service': source_service,
            },
            details=f"مزامنة مقاسات معتمدة من measurement-studio للطلب {clean_oid}",
            cur=c,
        )
    return updated_rows
