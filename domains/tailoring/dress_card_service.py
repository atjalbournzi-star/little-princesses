# domains/tailoring/dress_card_service.py
# Royal Dress Card & Atelier Hangtag Service
# Extracts and normalizes bespoke tailoring data for luxury dress cards

import hashlib
from decimal import Decimal
import pg_service
from services.pg.pg_production_measurements import merge_studio_measurements


def _clean_meas(v, unit: str = 'سم') -> str:
    """Normalizes a measurement value with unit awareness (Inches/CM)."""
    if v is None:
        return '—'
    s = str(v).strip()
    if s in ('', '0', '0.0', '0.00', 'None', 'null', '—'):
        return '—'
    is_inch = unit in ('إنش', 'inch', 'in', 'Inches')
    try:
        val = float(s.replace('سم', '').replace('cm', '').replace('إنش', '').strip())
        if is_inch:
            val_str = int(val) if val == int(val) else val
            return f"{val_str} إنش"
        val_str = int(val) if val == int(val) else val
        return f"{val_str} سم"
    except Exception:
        return f"{s} إنش" if is_inch else f"{s} سم"


def get_dress_card_payload(target_id: str) -> dict:
    """Retrieves and packages complete royal dress card information for an order."""
    if not target_id:
        return {'success': False, 'error': 'رقم الطلب أو الفاتورة مطلوب'}

    target = str(target_id).strip()
    tracking_data = pg_service.get_customer_order_tracking(target)

    if 'error' in tracking_data:
        return {'success': False, 'error': tracking_data['error']}

    d = tracking_data
    order_no = str(d.get('order_no') or d.get('id') or target)
    tot = Decimal(str(d.get('total') or 0))
    pd = Decimal(str(d.get('paid') or 0))
    rem = max(Decimal('0'), tot - pd)
    cur = str(d.get('currency') or 'YER')

    # Hash verification code for authenticity
    raw_hash = f"LP-DRESS-{order_no}-{tot}"
    verify_hash = hashlib.sha256(raw_hash.encode('utf-8')).hexdigest()[:8].upper()

    meas = merge_studio_measurements(d.get('measurements') or {}, d.get('studio_measurements_spec') or d.get('measurements_spec'))
    child_name = str(d.get('real_child_name') or d.get('child_name') or 'الأميرة الجميلة')
    customer_name = str(d.get('real_customer_name') or d.get('customer_name') or 'عزيزنا العميل')
    product_name = str(d.get('real_product_name') or d.get('product_name') or 'موديل أزياء راقي خاص')

    meas_unit = str(meas.get('unit') or 'سم').strip()
    is_inch = meas_unit in ('إنش', 'inch', 'in', 'Inches')

    # Comfort profile badges resolution
    raw_comfort = meas.get('comfort_profile') or []
    comfort_badges = []
    if isinstance(raw_comfort, str):
        if raw_comfort.startswith('[') and raw_comfort.endswith(']'):
            import ast
            try:
                raw_comfort = ast.literal_eval(raw_comfort)
            except Exception:
                raw_comfort = [raw_comfort.strip("[]'\" ")]
        elif raw_comfort.strip():
            raw_comfort = [c.strip() for c in raw_comfort.split(',') if c.strip()]
    if isinstance(raw_comfort, list):
        comfort_badges = [str(b).strip() for b in raw_comfort if str(b).strip()]

    # Child age & size-bracket resolution
    child_age = str(d.get('child_age') or d.get('age') or meas.get('estimated_age') or '').strip()
    if child_age and not any(w in child_age for w in ['سنة', 'سنوات', 'شهور', 'عمر']):
        child_age = f"{child_age} سنوات"

    # Discrete measurements cleaning with unit integrity
    d_len = _clean_meas(meas.get('dress_length') or meas.get('dress_len'), meas_unit)
    chest = _clean_meas(meas.get('chest') or meas.get('chest_circ'), meas_unit)
    waist = _clean_meas(meas.get('waist') or meas.get('waist_circ'), meas_unit)
    shoulder = _clean_meas(meas.get('shoulder') or meas.get('shoulder_w'), meas_unit)
    sleeve = _clean_meas(meas.get('sleeve_length') or meas.get('sleeve_len'), meas_unit)
    arm_hole = _clean_meas(meas.get('arm_hole') or meas.get('armpit_circ'), meas_unit)

    # Has discrete measurements if any circumference or detail was entered
    has_discrete = any(x != '—' for x in (chest, waist, shoulder, sleeve))
    is_standard_age_sizing = not has_discrete

    # Sizing description for elegant display
    if is_standard_age_sizing:
        age_label = child_age if child_age else 'الفئة العمرية القياسية'
        len_label = f" (طول الفستان: {d_len})" if d_len != '—' else ""
        sizing_summary = f"تفصيل معتمد حسب الفئة العمرية ({age_label}){len_label}"
    else:
        sizing_summary = "مقاسات تفصيلية مخصصة بالإنش" if is_inch else "مقاسات تفصيلية مخصصة بالسنتيمتر"

    # Dynamic White-Label Brand Info from Settings
    brand_info = {
        'name': 'مؤسسة الأميرات الصغيرات',
        'tagline': 'دار أزياء وتفصيل فساتين الأميرات الراقية | عراقة التصميم وأناقة الطفولة',
        'phone': '',
        'address': 'اليمن - صنعاء - شارع حدة',
        'logo_url': 'logo.svg'
    }
    try:
        settings = pg_service.get_system_settings()
        cp = settings.get('company') or settings.get('company_profile') or {}
        if cp:
            if cp.get('company_name'):
                brand_info['name'] = str(cp['company_name'])
            if cp.get('phone'):
                brand_info['phone'] = str(cp['phone'])
            if cp.get('address'):
                brand_info['address'] = str(cp['address'])
            if cp.get('logo_url') and cp.get('logo_url') != 'logo.png':
                brand_info['logo_url'] = str(cp['logo_url'])
    except Exception:
        pass

    order_date = str(d.get('order_date') or meas.get('meas_date') or d.get('created_at') or '')[:10]
    delivery_date = str(d.get('delivery_date') or d.get('due_date') or meas.get('event_date') or '')[:10]

    # Detection for Ready-to-Wear (RTW) / POS immediate sales
    order_no_str = str(order_no).upper()
    order_status_str = str(d.get('status') or d.get('production_status') or '')
    is_pos = order_no_str.startswith('POS-') or d.get('order_type') in ('pos', 'ready_made', 'ready_to_wear')
    is_rtw = is_pos or (any(k in order_status_str for k in ['جاهز للتسليم', 'تم التسليم', 'Delivered', 'Ready']) and not has_discrete)

    if is_rtw:
        card_type = 'ready_to_wear'
        card_title = 'وثيقة ملكية وضمان فستان جاهز 🛍️👑'
        card_badge = 'شراء فوري من المعرض وضمان أصلي ✔️'
        delivery_status_label = 'تم الشراء والاستلام الفوري من المعرض بنجاح ✔️'
        if not delivery_date or delivery_date == 'None':
            delivery_date = order_date
        if is_standard_age_sizing:
            age_label = child_age if child_age else 'المقاس القياسي المعتمد'
            sizing_summary = f"مقاس كولكشن جاهز معتمد ({age_label})"
    else:
        card_type = 'bespoke_tailoring'
        card_title = 'وثيقة حجز وتفصيل فستان ملكي 👑'
        card_badge = 'حجز مؤكد ومقاسات معتمدة 🏷️'
        delivery_status_label = delivery_date

    care_instructions = [
        'تنظيف جاف فاخر (Dry Clean Only) للحفاظ على بريق الأقمشة والتطريز الكريستالي',
        'كي بالبخار بدرجة حرارة خفيفة لمعالجة طبقات التول والأورجانزا',
        'الحفظ داخل حقيبة القماش الخاصة بالأميرات بعيداً عن الرطوبة وأشعة الشمس المباشرة'
    ]

    return {
        'success': True,
        'order_no': order_no,
        'order_id': d.get('id'),
        'order_date': order_date,
        'delivery_date': delivery_date,
        'delivery_status_label': delivery_status_label,
        'is_ready_to_wear': is_rtw,
        'card_type': card_type,
        'card_title': card_title,
        'card_badge': card_badge,
        'care_instructions': care_instructions,
        'customer_name': customer_name,
        'customer_phone': str(d.get('customer_phone') or ''),
        'child_name': child_name,
        'child_age': child_age or 'مقاس معتمد',
        'product_name': product_name,
        'product_image': str(d.get('product_image') or d.get('image_url') or ''),
        'fabric_type': str(d.get('fabric_type') or d.get('fabric') or 'أقمشة فاخرة خاصة'),
        'color': str(d.get('color') or 'حسب الاختيار المعتمد'),
        'status': str(d.get('status') or 'نشط'),
        'stage': str(d.get('current_stage') or d.get('stage') or 'قيد التجهيز ✂️'),
        'progress': int(d.get('factory_progress') or d.get('progress') or 20),
        'notes': str(d.get('notes') or ''),
        'is_standard_age_sizing': is_standard_age_sizing,
        'sizing_summary': sizing_summary,
        'measurements': {
            'dress_length': d_len,
            'chest': chest,
            'waist': waist,
            'shoulder': shoulder,
            'sleeve_length': sleeve,
            'arm_hole': arm_hole,
            'notes': str(meas.get('notes') or ''),
            'studio_lines': meas.get('studio_lines') or [],
            'source': str(meas.get('source') or ('measurement_studio' if meas.get('studio_lines') else 'manual')),
        },
        'financials': {
            'total': float(tot),
            'paid': float(pd),
            'remaining': float(rem),
            'delivery_fee': float(d.get('delivery_fee') or 0.0),
            'delivery_payment_mode': str(d.get('delivery_payment_mode') or 'DIRECT_TO_COURIER'),
            'currency': cur,
            'is_fully_paid': rem <= Decimal('0')
        },
        'verify_hash': f"LP-{verify_hash}",
        'comfort_profile': comfort_badges,
        'unit': meas_unit,
        'brand': brand_info
    }
