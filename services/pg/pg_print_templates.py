# services/pg/pg_print_templates.py
# Standardized 4-Template Print Suite (80mm Thermal, A4 Tax Invoice, Blind Atelier Work-Order, 50x30mm Hangtag)
# Architectural Standards: Strictly <= 220 lines per file | Decimal-Only | Western Digits

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from db_client import get_db_cursor
from services.pg.pg_whatsapp_notifications import to_western_digits
from services.pg.zatca_tlv import encode_zatca_tlv

DEC_0 = Decimal('0.00')
Q2 = Decimal('0.01')
VALID_TEMPLATES = ('thermal_80mm', 'tax_invoice_a4', 'atelier_work_order', 'hangtag_50x30')
_FORBIDDEN_ATELIER_KEYS = ('total_amount', 'subtotal', 'tax', 'discount', 'paid_amount', 'remaining_amount', 'deposit_amount', 'unit_price', 'total_price', 'selling_price')


def _dec2(val) -> Decimal:
    try:
        return Decimal(str(val if val not in (None, '') else '0')).quantize(Q2)
    except (InvalidOperation, ValueError, TypeError):
        return DEC_0


def _load_company_brand(cur) -> dict:
    cur.execute("SELECT to_regclass('public.company_profile') AS tbl;")
    row = None
    if (cur.fetchone() or {}).get('tbl'):
        cur.execute('SELECT * FROM public.company_profile LIMIT 1;')
        row = cur.fetchone()
    cp = dict(row) if row else {}
    return {
        'name': str(cp.get('company_name') or cp.get('legal_name') or cp.get('name') or 'الأميرات الصغيرات للأزياء'),
        'vat_number': to_western_digits(cp.get('vat_number') or cp.get('tax_number') or ''),
        'cr_number': to_western_digits(cp.get('cr_number') or cp.get('commercial_register') or ''),
        'phone': to_western_digits(cp.get('phone') or cp.get('mobile') or ''),
        'address': str(cp.get('address') or cp.get('city') or 'صنعاء - اليمن'),
        'bank_name': str(cp.get('bank_name') or ''),
        'iban': to_western_digits(cp.get('iban') or cp.get('bank_iban') or ''),
        'logo_url': str(cp.get('logo_url') or ''),
    }


def compute_delivery_sla(delivery_date_val, *, today: date | None = None) -> dict:
    ref_day = today or datetime.now(timezone.utc).date()
    if not delivery_date_val:
        return {'days_remaining': None, 'urgency': 'unscheduled', 'label_ar': 'غير محدد'}
    try:
        iso = str(delivery_date_val)[:10]
        target = date.fromisoformat(iso)
    except ValueError:
        return {'days_remaining': None, 'urgency': 'unscheduled', 'label_ar': 'غير محدد'}
    delta = (target - ref_day).days
    if delta < 0:
        return {'days_remaining': delta, 'urgency': 'overdue', 'label_ar': f'متأخر {abs(delta)} يوم'}
    if delta <= 2:
        return {'days_remaining': delta, 'urgency': 'critical', 'label_ar': 'اليوم' if delta == 0 else f'متبقي {delta} يوم'}
    if delta <= 5:
        return {'days_remaining': delta, 'urgency': 'warning', 'label_ar': f'متبقي {delta} أيام'}
    return {'days_remaining': delta, 'urgency': 'on_track', 'label_ar': f'متبقي {delta} يوم'}


def build_print_payload(template_type: str, entity_id: str, *, tenant_id: str = None, cur=None) -> dict:
    tpl = str(template_type or '').strip().lower()
    if tpl not in VALID_TEMPLATES:
        raise ValueError(f'Unsupported print template: {template_type!r}')

    def _run(c):
        brand = _load_company_brand(c)
        if tpl == 'hangtag_50x30':
            c.execute("SELECT i.id, i.item_code, i.name, i.category, i.style_code, COALESCE(i.selling_price, 0) AS selling_price, i.currency FROM public.inventory i WHERE i.id = %s OR i.item_code = %s LIMIT 1;", (entity_id, entity_id))
            item = c.fetchone()
            if not item:
                raise LookupError(f'Product/Item not found for hangtag: {entity_id}')
            barcode_val = to_western_digits(item.get('item_code') or item.get('style_code') or item['id'])
            return {
                'template': tpl, 'paper_mm': '50x30', 'brand': brand,
                'barcode': barcode_val, 'product_name': item['name'],
                'category': item.get('category') or '', 'price': str(_dec2(item.get('selling_price'))),
                'currency': item.get('currency') or 'YER',
            }

        c.execute("SELECT o.*, COALESCE(c.name, 'عميل') AS customer_name, COALESCE(c.phone, '') AS customer_phone, COALESCE(c.city, '') AS customer_city, COALESCE(c.street, '') AS customer_street FROM public.orders o LEFT JOIN public.customers c ON c.id = o.customer_id WHERE o.id = %s OR o.order_no = %s LIMIT 1;", (entity_id, entity_id))
        order = c.fetchone()
        if not order:
            raise LookupError(f'Order not found for print template: {entity_id}')
        c.execute('SELECT product_name, quantity, unit_price, total_price, tax_rate, tax_amount, age_size, color_name, notes, measurement_id FROM public.order_items WHERE order_id = %s ORDER BY id ASC;', (order['id'],))
        raw_items = [dict(r) for r in (c.fetchall() or [])]
        order_no = to_western_digits(order.get('order_no') or order['id'])
        sla = compute_delivery_sla(order.get('delivery_date'))

        if tpl == 'atelier_work_order':
            c.execute('SELECT * FROM public.measurements WHERE customer_id = %s ORDER BY created_at DESC LIMIT 1;', (order.get('customer_id'),))
            meas = dict(c.fetchone() or {})
            blind_items = [{'product_name': it.get('product_name') or '', 'quantity': int(it.get('quantity') or 1), 'age_size': to_western_digits(it.get('age_size') or ''), 'color_name': it.get('color_name') or '', 'notes': it.get('notes') or ''} for it in raw_items]
            payload = {
                'template': tpl, 'paper_mm': 'A4', 'blind_pricing': True, 'brand': {'name': brand['name'], 'logo_url': brand['logo_url']},
                'barcode': order_no, 'order_no': order_no, 'customer_name': order.get('customer_name') or '',
                'delivery_date': to_western_digits(str(order.get('delivery_date') or '')[:10]), 'sla': sla,
                'production_status': order.get('production_status') or order.get('status') or '',
                'dress_color': order.get('dress_color') or '', 'fabrics_data': order.get('fabrics_data') or '',
                'notes': order.get('notes') or '', 'items': blind_items, 'measurements': meas,
            }
            for k in _FORBIDDEN_ATELIER_KEYS:
                payload.pop(k, None)
            return payload

        sub, disc, tax, tot = _dec2(order.get('subtotal')), _dec2(order.get('discount')), _dec2(order.get('tax')), _dec2(order.get('total_amount'))
        paid, rem = _dec2(order.get('paid_amount')), _dec2(order.get('remaining_amount'))
        issue_iso = to_western_digits(str(order.get('order_date') or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')))
        qr_b64 = encode_zatca_tlv(brand['name'], brand['vat_number'] or '000000000000000', issue_iso, str(tot), str(tax))
        priced_items = [{'product_name': it.get('product_name') or '', 'quantity': int(it.get('quantity') or 1), 'age_size': to_western_digits(it.get('age_size') or ''), 'color_name': it.get('color_name') or '', 'unit_price': str(_dec2(it.get('unit_price'))), 'tax_rate': str(_dec2(it.get('tax_rate'))), 'tax_amount': str(_dec2(it.get('tax_amount'))), 'total_price': str(_dec2(it.get('total_price')))} for it in raw_items]
        return {
            'template': tpl, 'paper_mm': '80mm' if tpl == 'thermal_80mm' else 'A4', 'brand': brand,
            'order_no': order_no, 'issue_date': issue_iso, 'delivery_date': to_western_digits(str(order.get('delivery_date') or '')[:10]),
            'currency': order.get('currency') or 'YER', 'buyer': {'name': order.get('customer_name') or '', 'phone': to_western_digits(order.get('customer_phone') or ''), 'city': order.get('customer_city') or '', 'street': order.get('customer_street') or ''},
            'items': priced_items, 'subtotal': str(sub), 'discount': str(disc), 'tax': str(tax), 'total_amount': str(tot), 'paid_amount': str(paid), 'remaining_amount': str(rem),
            'zatca_qr_tlv': qr_b64, 'sla': sla,
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False, tenant_id=tenant_id) as local_cur:
        return _run(local_cur)


def get_atelier_sla_summary(*, tenant_id: str = None, limit: int = 30, cur=None) -> dict:
    lim = max(1, min(100, int(limit or 30)))
    def _run(c):
        c.execute("SELECT o.id, o.order_no, o.delivery_date, o.production_status, o.status, COALESCE(c.name, 'عميل') AS customer_name FROM public.orders o LEFT JOIN public.customers c ON c.id = o.customer_id WHERE o.delivery_date IS NOT NULL AND LOWER(COALESCE(o.status, '')) NOT IN ('delivered', 'cancelled', 'returned', 'تم التسليم', 'ملغي', 'مرتجع') ORDER BY o.delivery_date ASC LIMIT %s;", (lim,))
        items = []
        counts = {'overdue': 0, 'critical': 0, 'warning': 0, 'on_track': 0}
        for r in (c.fetchall() or []):
            sla = compute_delivery_sla(r.get('delivery_date'))
            urg = sla['urgency']
            if urg in counts:
                counts[urg] += 1
            items.append({'order_id': r['id'], 'order_no': to_western_digits(r.get('order_no') or r['id']), 'customer_name': r['customer_name'], 'delivery_date': to_western_digits(str(r.get('delivery_date'))[:10]), 'production_status': r.get('production_status') or r.get('status') or '', 'sla': sla})
        return {'counts': counts, 'orders': items}
    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False, tenant_id=tenant_id) as local_cur:
        return _run(local_cur)
