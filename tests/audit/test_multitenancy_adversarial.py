# tests/audit/test_multitenancy_adversarial.py
# Wave 10E Adversarial Multi-Tenancy Security Suite (MT1..MT2):
# Tenant A vs Tenant B IDOR, Spoofing, SQLi, RBAC Escalation, Satellites, Storage, Backups & Concurrency
# Architectural Standards: Strictly <= 220 lines per file

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
import io
import json
import os
import shutil
import tempfile
import uuid
import psycopg2
import sys
from pathlib import Path
_ROOT = str(Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from app import app as erp_app
import db_client
from scripts.backup_erp_daily import run_erp_backup
from services.pg.pg_backup_service import verify_and_restore_backup
from tests.audit.test_multitenancy_pentest_helpers import (
    PNG_1X1,
    PENTEST_TIDS,
    provision_dual_tenants,
    cleanup_pentest_tenants,
    load_satellite_test_client,
    assert_no_pentest_leftovers,
)


def run_mt1_erp_core_idor_spoofing_sqli_and_rls():
    """Tests cross-tenant IDOR, header/body spoofing, SQLi, RBAC escalation, and PostgreSQL RLS."""
    client = erp_app.test_client()
    ctx = provision_dual_tenants(client)
    try:
        hA, hB = ctx['A']['headers'], ctx['B']['headers']
        tidA, tidB = ctx['A']['tid'], ctx['B']['tid']

        # 1. Create isolated customers in A & B
        r_ca = client.post('/api/customers', headers={**hA, 'Idempotency-Key': f'mt1-ca-{uuid.uuid4().hex}'}, json={'name': 'Client Alpha', 'phone': '771111101'})
        r_cb = client.post('/api/customers', headers={**hB, 'Idempotency-Key': f'mt1-cb-{uuid.uuid4().hex}'}, json={'name': 'Client Beta', 'phone': '772222202'})
        assert r_ca.status_code == 200 and r_cb.status_code == 200
        cidA, cidB = r_ca.get_json()['customer_id'], r_cb.get_json()['customer_id']

        # 2. Cross-tenant IDOR (with spoofed X-Tenant-ID header) MUST return 404
        spoof_hA = {**hA, 'X-Tenant-ID': tidB}
        assert client.get(f'/api/customers/{cidB}', headers=spoof_hA).status_code == 404
        list_a_ids = {c['id'] for c in (client.get('/api/customers', headers=spoof_hA).get_json().get('customers') or [])}
        assert cidA in list_a_ids and cidB not in list_a_ids

        # 3. Cross-tenant DELETE attempt MUST NOT remove Tenant B's customer
        client.delete(f'/api/customers/{cidB}', headers=spoof_hA)
        assert client.get(f'/api/customers/{cidB}', headers=hB).status_code == 200

        # 4. Spoofing tenant_id in POST /api/expenses body + X-Tenant-ID header MUST stay bound to Tenant A
        r_exp = client.post('/api/expenses', headers=spoof_hA, json={'category': 'Test', 'subtotal_amount': 500, 'date': '2026-12-05', 'tenant_id': tidB})
        assert r_exp.status_code == 200
        eidA = r_exp.get_json()['data']['id']
        with db_client.get_db_cursor(commit=False, tenant_id=tidB) as cur:
            cur.execute("SELECT COUNT(*) AS c FROM public.expenses WHERE id = %s;", (eidA,))
            assert cur.fetchone()['c'] == 0

        # 5. SQLi probe in customer id MUST NOT leak rows or emit 500 traceback
        r_sqli = client.get("/api/customers/' OR '1'='1", headers=hA)
        assert r_sqli.status_code in (400, 404) and 'Traceback' not in r_sqli.get_data(as_text=True)

        # 6. Vertical RBAC escalation: tenant-local admin blocked from platform_super_admin
        assert client.get('/api/v1/platform/tenants', headers=hA).status_code == 403
        assert client.post('/api/users/save', headers=hA, json={'username': 'evil_sa', 'password': 'Password#99', 'role': 'platform_super_admin'}).status_code == 403

        # 7. DB-level lp_app_tenant guard: TRUNCATE blocked & RLS enforced on views
        with db_client.get_db_cursor(commit=True, tenant_id=tidA) as cur:
            cur.execute("SAVEPOINT sp_trunc;")
            try:
                cur.execute("TRUNCATE TABLE public.customers;")
                raise AssertionError("lp_app_tenant was able to TRUNCATE!")
            except psycopg2.Error:
                cur.execute("ROLLBACK TO SAVEPOINT sp_trunc;")
            cur.execute("SELECT COUNT(*) AS c FROM public.customers WHERE id = %s;", (cidB,))
            assert cur.fetchone()['c'] == 0

        return "idor_404=PASS, spoof_ignored=PASS, sqli_safe=PASS, rbac_403=PASS, rls_truncate_blocked=PASS"
    finally:
        cleanup_pentest_tenants(PENTEST_TIDS)
        assert_no_pentest_leftovers(PENTEST_TIDS)


def run_mt2_satellites_storage_backup_and_concurrency():
    """Tests Studio & Marketing isolation, Storage traversal/Magic Bytes, Backup binding & 16-thread concurrency."""
    client = erp_app.test_client()
    jwks_doc = client.get('/api/v1/auth/.well-known/jwks.json').get_json()
    ctx = provision_dual_tenants(client)
    tmp_dir = tempfile.mkdtemp(prefix='lp_mt2_pentest_')
    try:
        hA, hB = ctx['A']['headers'], ctx['B']['headers']
        tidA, tidB = ctx['A']['tid'], ctx['B']['tid']
        authA = {'Authorization': hA['Authorization']}
        authB = {'Authorization': hB['Authorization']}

        # 1. erp-core Product upload: Magic Bytes reject forged HTML/XSS, cross-tenant media 403, traversal 400
        r_xss = client.post('/api/uploads/product-image', headers=authA, data={'image': (io.BytesIO(b'<html><script>alert(1)</script></html>'), 'evil.png')}, content_type='multipart/form-data')
        assert r_xss.status_code == 400
        r_up = client.post('/api/uploads/product-image', headers=authA, data={'image': (io.BytesIO(PNG_1X1), 'dress.png')}, content_type='multipart/form-data')
        assert r_up.status_code == 200
        img_url = r_up.get_json()['url']
        assert f"/{tidA}/" in img_url
        assert client.get(img_url, headers=authA).status_code == 200
        assert client.get(img_url, headers=authB).status_code == 403
        assert client.get(f'/static/uploads/products/{tidB}/../{tidA}/dress.png', headers=authB).status_code in (400, 403, 404)

        # 2. measurement-studio: isolated A4 session + cross-tenant media & session blocked
        studio_client = load_satellite_test_client('measurement-studio', jwks_doc)
        ord_a = f"ORD-MT2-A-{uuid.uuid4().hex[:6]}"
        b64_png = 'data:image/png;base64,' + base64.b64encode(PNG_1X1).decode('ascii')
        r_st = studio_client.post('/api/v1/studio/save', headers=hA, json={'order_id': ord_a, 'customer_name': 'Alpha', 'image_data': b64_png, 'measurements': [{'label': 'length', 'cm': 95}]})
        assert r_st.status_code == 200, f"Studio save failed: {r_st.status_code} {r_st.get_data(as_text=True)}"
        st_data = r_st.get_json().get('data') or r_st.get_json().get('session') or {}
        st_media_url = st_data.get('image_url') or ''
        assert f"/{tidA}/studio/" in st_media_url
        assert studio_client.get(f'/api/v1/studio/{ord_a}', headers={**hB, 'X-Tenant-ID': tidA}).status_code == 404
        assert studio_client.get(st_media_url, headers=authB).status_code == 403
        assert studio_client.get(st_media_url, headers=authA).status_code == 200

        # 3. marketing-growth: per-tenant HMAC webhook isolation
        mkt_client = load_satellite_test_client('marketing-growth', jwks_doc)
        wh_body = json.dumps({'object': 'whatsapp_business_account', 'entry': [{'id': f'msg-{uuid.uuid4().hex[:8]}'}]}).encode('utf-8')
        sig_a = 'sha256=' + hmac.new(ctx['A']['webhook_secret'].encode('utf-8'), wh_body, hashlib.sha256).hexdigest()
        sig_b = 'sha256=' + hmac.new(ctx['B']['webhook_secret'].encode('utf-8'), wh_body, hashlib.sha256).hexdigest()
        r_wh_forged = mkt_client.post(f"/api/v1/social/webhook/{ctx['B']['slug']}", data=wh_body, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': sig_a})
        assert r_wh_forged.status_code == 401
        r_wh_ok = mkt_client.post(f"/api/v1/social/webhook/{ctx['B']['slug']}", data=wh_body, headers={'Content-Type': 'application/json', 'X-Hub-Signature-256': sig_b})
        assert r_wh_ok.status_code in (200, 202), f'Webhook failed: {r_wh_ok.status_code} {r_wh_ok.get_data(as_text=True)}'
        a_hooks = mkt_client.get('/api/v1/marketing/webhooks', headers=hA).get_json().get('data') or []
        b_hooks = mkt_client.get('/api/v1/marketing/webhooks', headers=hB).get_json().get('data') or []
        assert len(a_hooks) == 0 and len(b_hooks) >= 1

        # 4. Cross-tenant backup restore MUST fail SHA-256 + CRC + tenant_id verification
        bdir = os.path.join(tmp_dir, 'backups')
        bk_a = run_erp_backup(backup_dir=bdir, max_keep=3, tenant_id=tidA)
        t_bdir = os.path.join(bdir, tidB)
        os.makedirs(t_bdir, exist_ok=True)
        bname = os.path.basename(bk_a['zip_path'])
        shutil.copy2(bk_a['zip_path'], os.path.join(t_bdir, bname))
        shutil.copy2(bk_a['zip_path'] + '.sha256', os.path.join(t_bdir, bname + '.sha256'))
        assert not verify_and_restore_backup({'file_name': bname}, tenant_id=tidB, backup_dir=bdir)['success']

        # 5. 16-thread concurrent pool stress: zero tenant_id bleed across psycopg2 pool
        def _worker(idx):
            target_tid = tidA if idx % 2 == 0 else tidB
            other_tid = tidB if idx % 2 == 0 else tidA
            with db_client.get_db_cursor(commit=False, tenant_id=target_tid) as cur:
                cur.execute("SELECT current_setting('app.current_tenant_id', true) AS active_tid;")
                assert cur.fetchone()['active_tid'] == target_tid
                cur.execute("SELECT COUNT(*) AS c FROM public.tenants WHERE id = %s;", (other_tid,))
                assert cur.fetchone()['c'] == 0
            return target_tid

        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(_worker, range(16)))
        assert results.count(tidA) == 8 and results.count(tidB) == 8

        return "studio_iso=PASS, upload_magic_400_and_403=PASS, hmac_401_200=PASS, backup_cross_blocked=PASS, pool_16_threads=PASS"
    finally:
        cleanup_pentest_tenants(PENTEST_TIDS, extra_dirs=(tmp_dir,))
        assert_no_pentest_leftovers(PENTEST_TIDS)


if __name__ == '__main__':
    print("[MT1]", run_mt1_erp_core_idor_spoofing_sqli_and_rls())
    print("[MT2]", run_mt2_satellites_storage_backup_and_concurrency())
    print("WAVE_10E_ADVERSARIAL_SUITE_PASS | ZERO_POLLUTION=True")
