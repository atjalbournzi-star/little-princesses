# tests/audit/test_ops_ux1_pagination_pos_whatsapp.py
# Wave OPS_UX1 Permanent Check #69: Server-Side Pagination & SQLi Guard, Print Templates Suite,
# Atelier SLA, POS/Offline Contracts & Event-Driven WhatsApp Notifications (<= 200L, ZERO_POLLUTION=True)

from datetime import date
import pathlib
from db_client import get_db_cursor
from services.pg.pg_feature_flags import invalidate_flag_cache, set_feature_flag
from services.pg.pg_paginated_queries import DOMAIN_SPECS, query_paginated_domain, try_paginated_response
from services.pg.pg_pagination import MAX_PAGE_SIZE, parse_pagination_params
from services.pg.pg_print_templates import VALID_TEMPLATES, build_print_payload, compute_delivery_sla, get_atelier_sla_summary
from services.pg.pg_whatsapp_notifications import (
    enqueue_stage_notification,
    list_notification_logs,
    list_notification_templates,
    mask_phone,
    upsert_notification_template,
)

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_FORBIDDEN_PRICING = ('total_amount', 'subtotal', 'tax', 'paid_amount', 'remaining_amount', 'unit_price')


def _verify_pagination_and_sqli_guards(cur, tid: str):
    assert try_paginated_response('orders', {}) is None, 'Backward-compat empty params must stay legacy'
    clamped = parse_pagination_params({'page': '2', 'page_size': '999', 'sort_by': 'created_at', 'sort_dir': 'asc'}, allowed_sorts=DOMAIN_SPECS['orders']['sorts'], default_sort='created_at')
    assert clamped['page'] == 2 and clamped['page_size'] == MAX_PAGE_SIZE and clamped['sort_dir'] == 'ASC'

    for bad_sort in ('created_at; DROP TABLE orders--', '1=1', 'password_hash'):
        blocked = False
        try:
            parse_pagination_params({'sort_by': bad_sort}, allowed_sorts=DOMAIN_SPECS['orders']['sorts'], default_sort='created_at')
        except ValueError:
            blocked = True
        assert blocked, f'SQLi/invalid sort_by not rejected: {bad_sort}'

    for domain in ('orders', 'purchases', 'inventory', 'journal_entries', 'customers'):
        rows, meta = query_paginated_domain(domain, {'page': 1, 'page_size': 10, 'search': 'فستان'}, tenant_id=tid, cur=cur)
        assert isinstance(rows, list) and meta['page'] == 1 and meta['page_size'] == 10 and meta['total'] >= len(rows)


def _verify_print_templates_and_sla(cur, tid: str):
    ref = date(2026, 6, 15)
    assert compute_delivery_sla('2026-06-13', today=ref)['urgency'] == 'overdue'
    assert compute_delivery_sla('2026-06-16', today=ref)['urgency'] == 'critical'
    assert compute_delivery_sla('2026-06-19', today=ref)['urgency'] == 'warning'
    assert compute_delivery_sla('2026-06-25', today=ref)['urgency'] == 'on_track'
    assert compute_delivery_sla(None, today=ref)['urgency'] == 'unscheduled'

    sla_sum = get_atelier_sla_summary(tenant_id=tid, limit=10, cur=cur)
    assert 'counts' in sla_sum and isinstance(sla_sum['orders'], list)

    bad_tpl = False
    try:
        build_print_payload('unknown_tpl', 'NON-EXISTENT', cur=cur)
    except ValueError:
        bad_tpl = True
    assert bad_tpl and len(VALID_TEMPLATES) == 4

    cur.execute('SELECT id FROM public.orders ORDER BY created_at DESC LIMIT 1;')
    ord_row = cur.fetchone()
    if ord_row:
        oid = ord_row['id']
        th = build_print_payload('thermal_80mm', oid, cur=cur)
        a4 = build_print_payload('tax_invoice_a4', oid, cur=cur)
        wo = build_print_payload('atelier_work_order', oid, cur=cur)
        assert th['paper_mm'] == '80mm' and th['zatca_qr_tlv'] and a4['paper_mm'] == 'A4'
        assert wo['blind_pricing'] is True and all(k not in wo for k in _FORBIDDEN_PRICING)

    cur.execute('SELECT id FROM public.inventory ORDER BY created_at DESC LIMIT 1;')
    inv_row = cur.fetchone()
    if inv_row:
        ht = build_print_payload('hangtag_50x30', inv_row['id'], cur=cur)
        assert ht['paper_mm'] == '50x30' and ht['barcode']


def _verify_whatsapp_notifications_rls(cur, tid_a: str, tid_b: str):
    cur.execute("SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND relname IN ('customer_notification_templates', 'customer_notification_logs');")
    rls_rows = cur.fetchall()
    assert len(rls_rows) == 2 and all(r['relrowsecurity'] and r['relforcerowsecurity'] for r in rls_rows)

    calls = []
    def _mock_sender(digits, message):
        calls.append((digits, message))
        return {'ok': True, 'provider_message_id': 'wamid.ops_ux1_mock_001'}

    invalidate_flag_cache()
    cur.execute('SET LOCAL ROLE lp_app_tenant;')
    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_a,))
    set_feature_flag(tid_a, 'whatsapp.auto_notify', True, cur=cur)
    upsert_notification_template(tid_a, 'ready_for_fitting', 'جاهز للبروفة', 'مرحباً {customer_name} طلبك {order_no} جاهز للبروفة', quiet_start_hour=22, quiet_end_hour=8, cur=cur)
    assert len(list_notification_templates(tid_a, cur=cur)) >= 5

    raw_phone = '+967-777-123-456'
    r1 = enqueue_stage_notification(tid_a, 'ORD-UX1-01', 'ready_for_fitting', phone=raw_phone, variables={'customer_name': 'أمل'}, now_hour=14, sender_fn=_mock_sender, cur=cur)
    assert r1['queued'] and r1['status'] == 'SENT' and len(calls) == 1
    assert '777123456' not in r1['phone_masked'] and r1['phone_masked'] == mask_phone(raw_phone)
    assert r1['click_to_whatsapp_url'].startswith('https://wa.me/967777123456?text=')

    r_dup = enqueue_stage_notification(tid_a, 'ORD-UX1-01', 'ready_for_fitting', phone=raw_phone, variables={'customer_name': 'أمل'}, now_hour=14, sender_fn=_mock_sender, cur=cur)
    assert r_dup['duplicate'] and r_dup['status'] == 'DUPLICATE' and len(calls) == 1

    r_quiet = enqueue_stage_notification(tid_a, 'ORD-UX1-01', 'ready_for_pickup', phone=raw_phone, now_hour=23, sender_fn=_mock_sender, cur=cur)
    assert r_quiet['status'] == 'SKIPPED_QUIET_HOURS' and len(calls) == 1

    r_opt = enqueue_stage_notification(tid_a, 'ORD-UX1-01', 'invoice_sent', phone=raw_phone, opt_out=True, now_hour=14, sender_fn=_mock_sender, cur=cur)
    assert r_opt['status'] == 'SKIPPED_OPT_OUT' and len(calls) == 1

    assert len(list_notification_logs(tid_a, order_id='ORD-UX1-01', cur=cur)) == 3
    cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_b,))
    assert list_notification_logs(tid_b, order_id='ORD-UX1-01', cur=cur) == []
    invalidate_flag_cache()


def _verify_frontend_ux_contracts():
    fe = _ROOT / 'apps/web-erp/src'
    checks = [
        ('components/ui/PaginationBar.jsx', ('server-pagination-bar', 'السابق', 'التالي'), 120),
        ('features/orders/hooks/usePosFastOps.js', ('F2', 'F4', 'F8', 'Escape'), 220),
        ('components/ui/FittingSlaBadge.jsx', ('fitting-sla-badge', 'data-sla-urgency'), 220),
        ('components/print/TaxInvoiceA4Template.jsx', ('OfflineQrCode', 'tax-invoice-a4-template'), 220),
        ('components/header/SyncStatusBadge.jsx', ('sync-drafts-count', 'sync-pending-count'), 220),
        ('services/api/opsUxApi.js', ('getOrdersPage', 'getPrintPayload', 'dispatchStageNotification'), 220),
    ]
    for rel, tokens, max_l in checks:
        txt = (fe / rel).read_text(encoding='utf-8')
        assert len(txt.splitlines()) <= max_l, f'{rel} exceeds {max_l}L'
        for tok in tokens:
            assert tok in txt, f'{rel} missing contract token {tok}'
    tax_txt = (fe / 'components/print/TaxInvoiceA4Template.jsx').read_text(encoding='utf-8')
    assert '<table' not in tax_txt.lower() and 'dangerouslySetInnerHTML' not in tax_txt


def run_ops_ux1_pagination_pos_print_whatsapp():
    _verify_frontend_ux_contracts()
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute('SELECT id FROM public.tenants ORDER BY id ASC LIMIT 1;')
        tid_a = cur.fetchone()['id']
        tid_b = 'TENANT-OPS-UX1-ISO'
        cur.execute('SAVEPOINT sp_ops_ux1;')
        cur.execute('SELECT * FROM public.tenants WHERE id = %s;', (tid_a,))
        row_b = dict(cur.fetchone())
        row_b['id'] = tid_b
        for k, v in (('slug', 'ops-ux1-iso'), ('subdomain', 'ops-ux1-iso'), ('name', 'OPS UX1 Isolation'), ('code', 'OPSUX1')):
            if k in row_b and (k != 'code' or row_b[k]): row_b[k] = v
        cols = list(row_b.keys())
        cur.execute(f"INSERT INTO public.tenants ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) ON CONFLICT (id) DO NOTHING;", [row_b[c] for c in cols])
        _verify_pagination_and_sqli_guards(cur, tid_a)
        _verify_print_templates_and_sla(cur, tid_a)
        _verify_whatsapp_notifications_rls(cur, tid_a, tid_b)
        cur.execute('ROLLBACK TO SAVEPOINT sp_ops_ux1;')
    return 'OPS_UX1_PASS (pagination_5domains+sqli=OK, print_4tpl+blind_atelier+sla=OK, pos_shortcuts+offline_drafts=OK, wa_rls+idem+quiet+optout=OK, ZERO_POLLUTION=True)'
