# tests/audit/test_integration_webhooks_contracts.py
# Permanent Zero-Pollution Webhook Hardening & Strict Contract / Zero-Float Audit (INT2)
# Architectural Standards: Strictly <= 220 lines per file

import concurrent.futures
import hashlib
import hmac
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
import db_client
from app import app as erp_app
from erp_core.shared.object_storage import resolve_media_url
from services.pg.pg_production_measurements import build_canonical_studio_spec
from services.security.token_auth import generate_service_token
from services.security.jwt_keys import get_jwks_document
from tests.audit.test_multitenancy_pentest_helpers import (
    assert_no_pentest_leftovers,
    cleanup_pentest_tenants,
    load_satellite_test_client,
    provision_dual_tenants,
)

ROOT_DIR = Path(__file__).resolve().parents[2]


def _hmac_sig(secret: str, raw: bytes) -> str:
    return 'sha256=' + hmac.new(secret.encode('utf-8'), raw, hashlib.sha256).hexdigest()


def _test_webhook_hardening(mkt_client, ctx: dict):
    slug_a, sec_a, tid_a = ctx['A']['slug'], ctx['A']['webhook_secret'], ctx['A']['tid']
    slug_b, sec_b, tid_b = ctx['B']['slug'], ctx['B']['webhook_secret'], ctx['B']['tid']
    url_a, url_b = f'/api/v1/social/webhook/{slug_a}', f'/api/v1/social/webhook/{slug_b}'

    # 1. Forged / empty / cross-tenant HMAC -> 401 before write tx
    payload = json.dumps({'object': 'whatsapp_business_account', 'entry': [{'id': f'wh-seq-{uuid.uuid4().hex[:8]}'}]}).encode('utf-8')
    for hdrs in (
        {'Content-Type': 'application/json'},
        {'Content-Type': 'application/json', 'X-Hub-Signature-256': 'sha256=00bad'},
        {'Content-Type': 'application/json', 'X-Hub-Signature-256': _hmac_sig(sec_a, payload)},
    ):
        r = mkt_client.post(url_b, data=payload, headers=hdrs)
        assert r.status_code == 401, f"Expected 401 on bad/cross-tenant HMAC, got {r.status_code}"

    # 2. Sequential 3x replay -> 202 then 2x 200 duplicate=True, 1 DB row
    sig_a = _hmac_sig(sec_a, payload)
    statuses_seq = []
    for _ in range(3):
        r = mkt_client.post(url_a, data=payload, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': sig_a})
        statuses_seq.append((r.status_code, r.get_json().get('duplicate')))
    assert statuses_seq == [(202, False), (200, True), (200, True)], f"Unexpected seq replay: {statuses_seq}"

    # 3. Concurrent 3x replay via ThreadPoolExecutor -> exactly one 202 + two 200 duplicate=True
    conc_payload = json.dumps({'object': 'whatsapp_business_account', 'entry': [{'id': f'wh-conc-{uuid.uuid4().hex[:8]}'}]}).encode('utf-8')
    conc_sig = _hmac_sig(sec_a, conc_payload)
    mkt_app = mkt_client.application

    def _fire(_idx):
        with mkt_app.test_client() as tc:
            r = tc.post(url_a, data=conc_payload, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': conc_sig})
            return r.status_code, (r.get_json() or {}).get('duplicate')

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        conc_res = list(pool.map(_fire, range(3)))
    assert sorted(conc_res) == [(200, True), (200, True), (202, False)], f"Concurrent replay race failed: {conc_res}"

    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM marketing.raw_platform_events WHERE tenant_id = %s;", (tid_a,))
        assert cur.fetchone()['c'] == 2, 'Expected exactly 2 unique webhook rows (seq + conc)'
        cur.execute("SELECT COUNT(*) AS c FROM marketing.raw_platform_events WHERE tenant_id = %s;", (tid_b,))
        assert cur.fetchone()['c'] == 0, 'Rejected HMAC wrote rows to Tenant B!'

    # 4. Non-existent & inactive (is_active=FALSE) tenants -> 404
    assert mkt_client.post('/api/v1/social/webhook/nonexistent-tenant-999', data=payload, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': sig_a}).status_code == 404
    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("UPDATE marketing.tenant_webhook_configs SET is_active = FALSE WHERE tenant_id = %s;", (tid_b,))
    try:
        assert mkt_client.post(url_b, data=payload, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': _hmac_sig(sec_b, payload)}).status_code == 404
    finally:
        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute("UPDATE marketing.tenant_webhook_configs SET is_active = TRUE WHERE tenant_id = %s;", (tid_b,))

    # 5. Valid HMAC + malformed JSON / non-object / empty / missing fields -> 400
    for bad_raw in (b'', b'{not-json', b'[1,2,3]', b'{}', b'{"unrelated":1}'):
        r_bad = mkt_client.post(url_a, data=bad_raw, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': _hmac_sig(sec_a, bad_raw)})
        assert r_bad.status_code == 400, f"Expected 400 for bad webhook body {bad_raw!r}, got {r_bad.status_code}"


def _test_contracts_zero_float_and_service_jwt(erp_client, mkt_client, studio_client, st_storage, ctx: dict):
    tid_a, hA = ctx['A']['tid'], ctx['A']['headers']

    # 1. OpenAPI 3.1 + erp_contracts.json SSOT alignment
    oa = erp_client.get('/api/v1/openapi.json')
    assert oa.status_code == 200
    oa_doc = oa.get_json()
    assert oa_doc.get('openapi') == '3.1.0' and '/api/v1/internal/atelier/measurements-sync' in (oa_doc.get('paths') or {})
    contracts = json.loads((ROOT_DIR / 'shared' / 'contracts' / 'erp_contracts.json').read_text(encoding='utf-8'))
    assert contracts['vat']['standard_rate'] == '0.1500' and isinstance(contracts['vat']['standard_rate'], str)

    # 2. Dual-Read image contract (erp-core + measurement-studio)
    assert resolve_media_url('https://cdn/a.png', 'data:image/png;base64,old') == 'https://cdn/a.png'
    assert resolve_media_url('', 'data:image/png;base64,old') == 'data:image/png;base64,old'
    assert st_storage.apply_dual_read({'image_url': 'https://cdn/s.png', 'image_data': 'legacy'})['resolved_image_url'] == 'https://cdn/s.png'
    assert st_storage.apply_dual_read({'image_url': '', 'image_data': 'legacy'})['resolved_image_url'] == 'legacy'

    # 3. Zero-Float across erp-core, measurement-studio, marketing-growth + invalid monetary rejection
    r_prod = erp_client.post('/api/products', headers=hA, json={'name': 'ZeroFloat Dress', 'category': 'Evening', 'sell_price': '320.50'})
    assert r_prod.status_code == 200, r_prod.get_data(as_text=True)
    p_body = r_prod.get_json()
    assert isinstance(p_body.get('sell_price'), str) and p_body['sell_price'] == '320.50', f"Float leaked in erp-core: {p_body.get('sell_price')!r}"
    for bad_val in ('NaN', '-15.5', 'not-a-number', True):
        rb = erp_client.post('/api/products', headers=hA, json={'name': 'Bad Price', 'category': 'Evening', 'sell_price': bad_val})
        assert rb.status_code in (400, 422), f"Invalid sell_price {bad_val!r} accepted: {rb.status_code}"

    spec = build_canonical_studio_spec([{'id': 'chest', 'rawMm': '645', 'finalCm': '64.50'}], session_id='S-1')
    assert isinstance(spec.get('chest'), str) and spec['chest'] == '64.50'
    assert json.loads(studio_client.application.json.dumps({'v': Decimal('12.34')}))['v'] == '12.34'
    assert json.loads(mkt_client.application.json.dumps({'v': Decimal('99.95')}))['v'] == '99.95'

    # 4. Service JWT scope & tid guards + non-object JSON -> 400 (never 500)
    tok_sync_ok = generate_service_token('measurement-studio', ['atelier:measurements:sync'], audience='erp-core', tenant_id=tid_a)
    tok_bad_scope = generate_service_token('measurement-studio', ['wrong:scope'], audience='erp-core', tenant_id=tid_a)
    tok_bad_tid = generate_service_token('measurement-studio', ['atelier:measurements:sync'], audience='erp-core', tenant_id='default')
    tok_mkt_ok = generate_service_token('erp-core', ['marketing:attribution:sync'], audience='marketing-growth', tenant_id=tid_a)
    tok_mkt_bad = generate_service_token('erp-core', ['other:scope'], audience='marketing-growth', tenant_id=tid_a)

    sync_url = '/api/v1/internal/atelier/measurements-sync'
    assert erp_client.post(sync_url, json={'order_id': 'O1'}, headers={'Idempotency-Key': 'k1'}).status_code == 401
    assert erp_client.post(sync_url, json={'order_id': 'O1'}, headers={**hA, 'Idempotency-Key': 'k2'}).status_code == 403
    assert erp_client.post(sync_url, json={'order_id': 'O1'}, headers={'Authorization': f'Bearer {tok_bad_scope}', 'Idempotency-Key': 'k3'}).status_code == 403
    assert erp_client.post(sync_url, json={'order_id': 'O1'}, headers={'Authorization': f'Bearer {tok_bad_tid}', 'Idempotency-Key': 'k4'}).status_code in (401, 403)
    assert erp_client.post(sync_url, data='[1,2]', content_type='application/json', headers={'Authorization': f'Bearer {tok_sync_ok}', 'Idempotency-Key': 'k5'}).status_code == 400

    attr_url = '/api/v1/internal/marketing/attribution-sync'
    assert mkt_client.post(attr_url, json={'campaign_id': 'C1', 'order_id': 'O1'}, headers={'Idempotency-Key': 'm1'}).status_code == 401
    assert mkt_client.post(attr_url, json={'campaign_id': 'C1', 'order_id': 'O1'}, headers={'Authorization': f'Bearer {tok_mkt_bad}', 'Idempotency-Key': 'm2'}).status_code == 403
    assert mkt_client.post(attr_url, data='[1,2]', content_type='application/json', headers={'Authorization': f'Bearer {tok_mkt_ok}', 'Idempotency-Key': 'm3'}).status_code == 400
    for bad_amt in ('NaN', '-5', 'xyz', True):
        r_ba = mkt_client.post(attr_url, json={'campaign_id': 'C1', 'order_id': 'O1', 'attributed_revenue': bad_amt}, headers={'Authorization': f'Bearer {tok_mkt_ok}', 'Idempotency-Key': f'm-{uuid.uuid4().hex[:6]}'})
        assert r_ba.status_code in (400, 422), f"Invalid attribution amount {bad_amt!r} accepted: {r_ba.status_code}"
    assert studio_client.post('/api/v1/studio/save', data='[1,2]', content_type='application/json', headers=hA).status_code == 400


def run_int2_webhook_hardening_and_contracts():
    erp_client = erp_app.test_client()
    jwks_doc = get_jwks_document()
    try:
        ctx = provision_dual_tenants(erp_client)
        studio_client = load_satellite_test_client('measurement-studio', jwks_doc)
        st_storage = sys.modules['storage']
        mkt_client = load_satellite_test_client('marketing-growth', jwks_doc)
        _test_webhook_hardening(mkt_client, ctx)
        _test_contracts_zero_float_and_service_jwt(erp_client, mkt_client, studio_client, st_storage, ctx)
        return "webhook_3x_seq+conc=OK, hmac_401+inactive_404+bad_json_400=OK, openapi3.1+zero_float+dual_read+svc_jwt=OK"
    finally:
        cleanup_pentest_tenants()
        assert_no_pentest_leftovers()
