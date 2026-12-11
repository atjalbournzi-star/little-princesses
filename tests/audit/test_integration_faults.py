# tests/audit/test_integration_faults.py
# Permanent Zero-Pollution Fault Injection & Cross-Service Resilience Audit (INT1)
# Architectural Standards: Strictly <= 220 lines per file

import base64
import io
import json
import os
import sys
import urllib.error
import uuid
from unittest.mock import patch
import db_client
from app import app as erp_app
from erp_core.shared import object_storage as core_storage
from services.security.jwt_keys import get_jwks_document, get_private_key_pem
from tests.audit.test_multitenancy_pentest_helpers import (
    PNG_1X1,
    assert_no_pentest_leftovers,
    cleanup_pentest_tenants,
    load_satellite_test_client,
    provision_dual_tenants,
)


def _http_err(code: int, url: str = 'https://mock.local/fault'):
    return urllib.error.HTTPError(url, code, f'HTTP {code}', {}, io.BytesIO(b'upstream error'))


def _has_arabic(text: str) -> bool:
    return any('\u0600' <= ch <= '\u06ff' for ch in str(text or ''))


def _test_core_storage_faults(erp_client, headers_a: dict, data_uri: str):
    env_supa = {'STORAGE_PROVIDER': 'supabase', 'SUPABASE_URL': 'https://mock.invalid', 'SUPABASE_SERVICE_ROLE_KEY': 'mock-key'}
    faults = [TimeoutError('storage timeout'), _http_err(500), _http_err(503), _http_err(429)]
    with patch.dict(os.environ, env_supa, clear=False):
        for exc in faults:
            with patch.object(core_storage.urllib.request, 'urlopen', side_effect=exc):
                resp = erp_client.post('/api/products', headers=headers_a, json={
                    'name': 'Fault Dress', 'category': 'Evening', 'sell_price': '250.00', 'image_data': data_uri,
                })
                assert resp.status_code in (502, 503), f"Expected 502/503, got {resp.status_code}: {resp.get_data(as_text=True)}"
                raw = resp.get_data(as_text=True)
                body = resp.get_json() or {}
                msg = str(body.get('error') or body.get('message') or '')
                assert 'traceback' not in raw.lower() and _has_arabic(msg), f"Unsafe storage error: {body}"

    class _BadS3:
        def put_object(self, **_kw): raise RuntimeError('s3 outage')

    with patch.dict(os.environ, {'STORAGE_PROVIDER': 's3', 'S3_BUCKET': 'mock-bucket', 'S3_ACCESS_KEY_ID': 'k'}, clear=False):
        with patch.dict(sys.modules, {'boto3': type('M', (), {'client': staticmethod(lambda *a, **k: _BadS3())})()}):
            resp = erp_client.post('/api/products', headers=headers_a, json={
                'name': 'S3 Fault Dress', 'category': 'Evening', 'sell_price': '200.00', 'image_data': data_uri,
            })
            assert resp.status_code == 503 and 'traceback' not in resp.get_data(as_text=True).lower()

    prods = erp_client.get('/api/products', headers=headers_a).get_json().get('data') or []
    assert len(prods) == 0, f"Partial product leaked after storage fault: {prods}"


def _test_studio_storage_sync_and_jwks(erp_client, ctx: dict, jwks_doc: dict, data_uri: str):
    studio_client = load_satellite_test_client('measurement-studio', jwks_doc)
    st_storage = sys.modules['storage']
    st_sync = sys.modules['erp_sync_client']
    st_sec = sys.modules['security']
    hA = ctx['A']['headers']

    # 1. Studio storage faults -> no partial DB record, clean Arabic error
    env_supa = {'STORAGE_PROVIDER': 'supabase', 'SUPABASE_URL': 'https://mock.invalid', 'SUPABASE_SERVICE_ROLE_KEY': 'mock-key'}
    with patch.dict(os.environ, env_supa, clear=False):
        for exc in (TimeoutError('studio timeout'), _http_err(503), _http_err(429)):
            with patch.object(st_storage.urllib.request, 'urlopen', side_effect=exc):
                r = studio_client.post('/api/v1/studio/save', headers=hA, json={
                    'order_id': 'ORD-FAULT-ST', 'customer_name': 'Test', 'image_data': data_uri, 'measurements_data': [],
                })
                rb = r.get_json() or {}
                assert r.status_code in (502, 503) and 'traceback' not in r.get_data(as_text=True).lower() and _has_arabic(rb.get('error') or rb.get('message'))
    r_rec = studio_client.get('/api/v1/studio/recent', headers=hA)
    assert r_rec.status_code == 200 and len(r_rec.get_json().get('data') or []) == 0

    # 2. Save valid draft session locally (raw mm preserved), simulate erp-core outage, then idempotent retry
    raw_lines = [{'id': 'chest', 'nameAr': 'محيط الصدر', 'rawMm': 640, 'garmentMm': 640, 'finalCm': '64.00'}]
    with patch.dict(os.environ, {'STORAGE_PROVIDER': 'local', 'SERVICE_JWT_PRIVATE_KEY_PEM': get_private_key_pem()}, clear=False):
        r_save = studio_client.post('/api/v1/studio/save', headers=hA, json={
            'order_id': 'ORD-SYNC-INT1', 'customer_name': 'Amira', 'image_data': data_uri, 'measurements_data': raw_lines,
        })
        assert r_save.status_code == 200, r_save.get_data(as_text=True)
        sess_id = r_save.get_json()['data']['id']
        idem_key = f"int1-sync-{uuid.uuid4().hex[:10]}"

        # Outage: Timeout & 503 -> 502 sync_pending=True (no hang, safe Arabic msg)
        for exc in (TimeoutError('erp down'), _http_err(503)):
            with patch.object(st_sync.urllib.request, 'urlopen', side_effect=exc):
                r_fail = studio_client.post('/api/v1/studio/approve', headers={**hA, 'Idempotency-Key': idem_key}, json={'id': sess_id})
                b_fail = r_fail.get_json()
                assert r_fail.status_code == 502 and b_fail.get('sync_pending') is True and _has_arabic(b_fail.get('message'))

        # Recovery bridge: forward studio urlopen -> erp_client in-process with same Idempotency-Key
        def _bridge(req, timeout=10):
            hdrs = {k: v for k, v in req.header_items()}
            res = erp_client.post('/api/v1/internal/atelier/measurements-sync', data=req.data, headers=hdrs, content_type='application/json')
            raw_b = res.get_data()
            if res.status_code >= 400:
                raise urllib.error.HTTPError(req.full_url, res.status_code, 'err', {}, io.BytesIO(raw_b))
            class _Resp:
                status = res.status_code
                def read(self): return raw_b
                def __enter__(self): return self
                def __exit__(self, *a): return False
            return _Resp()

        with patch.object(st_sync.urllib.request, 'urlopen', side_effect=_bridge):
            r_ok1 = studio_client.post('/api/v1/studio/approve', headers={**hA, 'Idempotency-Key': idem_key}, json={'id': sess_id})
            r_ok2 = studio_client.post('/api/v1/studio/approve', headers={**hA, 'Idempotency-Key': idem_key}, json={'id': sess_id})
        assert r_ok1.status_code == 200 and r_ok1.get_json().get('sync_pending') is False
        assert r_ok2.status_code == 200 and r_ok2.get_json().get('sync_pending') is False
        assert r_ok1.get_json()['data']['measurements_data'][0]['rawMm'] == 640

        with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SELECT COUNT(*) AS c FROM public.audit_logs WHERE tenant_id = %s AND action = 'MEASUREMENTS_SYNC' AND new_values::text LIKE %s;", (ctx['A']['tid'], f'%{idem_key}%'))
            assert cur.fetchone()['c'] == 1, 'Duplicate MEASUREMENTS_SYNC audit row created on retry!'

    # 3. JWKS temporary outage -> measurement-studio keeps working from stale cache
    st_sec._JWKS_CACHE['fetched_at'] = 0.0
    with patch.object(st_sec.urllib.request, 'urlopen', side_effect=TimeoutError('jwks outage')):
        r_jwks = studio_client.get('/api/v1/studio/recent', headers=hA)
        assert r_jwks.status_code == 200, f"Studio failed on JWKS outage despite cache: {r_jwks.status_code}"


def _test_marketing_jwks_and_nlp_poison_pill(ctx: dict, jwks_doc: dict):
    mkt_client = load_satellite_test_client('marketing-growth', jwks_doc)
    mkt_sec = sys.modules['security']
    mkt_nlp = sys.modules['nlp_worker']
    mkt_social = sys.modules['repository_social']

    # 1. JWKS temporary outage -> marketing-growth keeps working from stale cache
    mkt_sec._JWKS_CACHE['fetched_at'] = 0.0
    with patch.object(mkt_sec.urllib.request, 'urlopen', side_effect=_http_err(503)):
        r_dash = mkt_client.get('/api/v1/social/dashboard', headers=ctx['A']['headers'])
        assert r_dash.status_code == 200, f"Marketing failed on JWKS outage despite cache: {r_dash.status_code}"

    # 2. Poison pill in nlp_worker -> increments retry_count up to dead_letter without infinite retry or blocking Tenant B
    ev_bad = mkt_social.record_webhook_event('WhatsApp Business', 'message', {'text': 'POISON_PILL_EVENT'}, f'poison-{uuid.uuid4().hex[:8]}', tenant_id=ctx['A']['tid'])['event']
    ev_ok = mkt_social.record_webhook_event('WhatsApp Business', 'message', {'text': 'بكم فستان لؤلؤي رائع', 'phone': '777000111'}, f'good-{uuid.uuid4().hex[:8]}', tenant_id=ctx['B']['tid'])['event']

    orig_nlp = mkt_nlp.analyze_arabic_nlp_text
    def _faulty_nlp(txt):
        if 'POISON_PILL_EVENT' in str(txt):
            raise RuntimeError('Simulated transient poison pill crash')
        return orig_nlp(txt)

    with patch.object(mkt_nlp, 'analyze_arabic_nlp_text', side_effect=_faulty_nlp):
        for _ in range(mkt_nlp.MAX_RETRIES + 2):
            mkt_nlp.process_webhook_event(ev_bad['event_id'], 'WhatsApp Business', {'text': 'POISON_PILL_EVENT'}, tenant_id=ctx['A']['tid'])
        mkt_nlp.process_webhook_event(ev_ok['event_id'], 'WhatsApp Business', {'text': 'بكم فستان لؤلؤي رائع', 'phone': '777000111'}, tenant_id=ctx['B']['tid'])

    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT status, retry_count, error FROM marketing.raw_platform_events WHERE event_id = %s;", (ev_bad['event_id'],))
        bad_row = cur.fetchone()
        cur.execute("SELECT status, retry_count FROM marketing.raw_platform_events WHERE event_id = %s;", (ev_ok['event_id'],))
        ok_row = cur.fetchone()
    assert bad_row['status'] == 'dead_letter' and int(bad_row['retry_count']) == mkt_nlp.MAX_RETRIES and bad_row['error'], f"Unexpected poison state: {bad_row}"
    assert ok_row['status'] == 'processed' and int(ok_row['retry_count'] or 0) == 0, f"Tenant B affected by Tenant A poison pill: {ok_row}"


def run_int1_integration_faults_and_resilience():
    erp_client = erp_app.test_client()
    jwks_doc = get_jwks_document()
    data_uri = 'data:image/png;base64,' + base64.b64encode(PNG_1X1).decode('ascii')
    try:
        ctx = provision_dual_tenants(erp_client)
        _test_core_storage_faults(erp_client, ctx['A']['headers'], data_uri)
        _test_studio_storage_sync_and_jwks(erp_client, ctx, jwks_doc, data_uri)
        _test_marketing_jwks_and_nlp_poison_pill(ctx, jwks_doc)
        return "storage_faults(500/503/429/timeout)=OK, studio_sync_retry+rawMm=OK, jwks_stale_cache=OK, nlp_poison_dead_letter=OK"
    finally:
        cleanup_pentest_tenants()
        assert_no_pentest_leftovers()
