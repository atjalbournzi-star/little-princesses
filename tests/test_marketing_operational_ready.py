# -*- coding: utf-8 -*-
# tests/test_marketing_operational_ready.py
# Verification for Marketing & Growth Operational Readiness, Manual CRUD, Internal Attribution Sync & Fail-Open Bridge
# Architectural Standards: Strictly <= 220 lines per file

import importlib.util
import os
import sys
import time
import unittest
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def _load_marketing_app():
    svc_dir = os.path.join(ROOT, 'services', 'marketing-growth')
    orig = list(sys.path)
    sys.path.insert(0, svc_dir)
    for mod in (
        'config', 'db', 'security', 'repository', 'repository_social',
        'repository_analytics', 'repository_attribution', 'repository_ai',
        'routes_marketing', 'routes_marketing_ai', 'routes_internal', 'routes_social', 'nlp_worker', 'app',
    ):
        sys.modules.pop(mod, None)
    try:
        spec = importlib.util.spec_from_file_location('mkt_app_ready', os.path.join(svc_dir, 'app.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path[:] = orig


class TestMarketingOperationalReady(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from app import app as erp_app
        from services.security.token_auth import generate_auth_token, generate_service_token
        os.environ['ENABLE_ASYNC_WORKER'] = 'false'
        cls.erp_client = erp_app.test_client()
        jwks_doc = cls.erp_client.get('/api/v1/auth/.well-known/jwks.json').get_json()
        import json
        from jwt.algorithms import RSAAlgorithm
        from cryptography.hazmat.primitives import serialization
        pub_key = RSAAlgorithm.from_jwk(json.dumps(jwks_doc['keys'][0]))
        cls._prev_pem = os.environ.get('JWKS_PUBLIC_KEY_PEM')
        os.environ['JWKS_PUBLIC_KEY_PEM'] = pub_key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
        cls.mkt_mod = _load_marketing_app()
        cls.mkt_client = cls.mkt_mod.create_app().test_client()
        cls.admin_token = generate_auth_token({'id': 'u-adm', 'username': 'admin', 'role': 'admin'})
        cls.tailor_token = generate_auth_token({'id': 'u-tlr', 'username': 'tailor1', 'role': 'tailor'})
        cls.gen_svc_token = staticmethod(generate_service_token)
        cls.test_tag = uuid.uuid4().hex[:8]
        cls.created_camp_id = f"CAMP-TEST-{cls.test_tag}"
        cls.created_cnt_id = f"CNT-TEST-{cls.test_tag}"

    @classmethod
    def tearDownClass(cls):
        import db_client
        with db_client.get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM marketing.attribution_sync_log WHERE idempotency_key LIKE %s;", (f"test-attr-{cls.test_tag}%",))
            cur.execute("DELETE FROM marketing.content WHERE content_id = %s;", (cls.created_cnt_id,))
            cur.execute("DELETE FROM marketing.campaigns WHERE campaign_id = %s;", (cls.created_camp_id,))
        if cls._prev_pem is None:
            os.environ.pop('JWKS_PUBLIC_KEY_PEM', None)
        else:
            os.environ['JWKS_PUBLIC_KEY_PEM'] = cls._prev_pem

    def test_01_auth_and_rbac_guards(self):
        h = self.mkt_client.get('/health')
        self.assertEqual(h.status_code, 200)
        for method, path in [
            ('GET', '/api/v1/marketing/platforms'),
            ('PUT', '/api/v1/marketing/campaigns/X'),
            ('POST', '/api/v1/marketing/content'),
            ('PUT', '/api/v1/marketing/ai/weights'),
            ('POST', '/api/v1/internal/marketing/attribution-sync'),
        ]:
            r = self.mkt_client.open(path, method=method, json={})
            self.assertEqual(r.status_code, 401, f"Expected 401 for {method} {path}, got {r.status_code}")
        r_tlr = self.mkt_client.get('/api/v1/marketing/campaigns', headers={'Authorization': f'Bearer {self.tailor_token}'})
        self.assertEqual(r_tlr.status_code, 403)

    def test_02_manual_campaign_platform_content_and_weights(self):
        hdrs = {'Authorization': f'Bearer {self.admin_token}'}
        r_plat = self.mkt_client.put('/api/v1/marketing/platforms/inst_01', json={'account_name': '@little_princesses_ye'}, headers=hdrs)
        self.assertEqual(r_plat.status_code, 200, r_plat.get_data(as_text=True))

        r_cmp = self.mkt_client.post('/api/v1/marketing/campaigns', json={
            'campaign_id': self.created_camp_id, 'campaign_name': 'حملة اختبار الصيف',
            'platform': 'Instagram', 'budget': '50000', 'actual_spend': '10000', 'status': 'نشط',
        }, headers=hdrs)
        self.assertEqual(r_cmp.status_code, 200)

        r_upd = self.mkt_client.put(f'/api/v1/marketing/campaigns/{self.created_camp_id}', json={
            'budget': '60000', 'status': 'متوقف',
        }, headers=hdrs)
        self.assertEqual(r_upd.status_code, 200)
        self.assertEqual(r_upd.get_json()['data']['status'], 'متوقف')

        r_cnt = self.mkt_client.post('/api/v1/marketing/content', json={
            'content_id': self.created_cnt_id, 'platform': 'Instagram', 'content_type': 'Reel',
            'campaign_id': self.created_camp_id, 'caption': 'فستان أميرات لؤلؤي', 'views': 1200, 'likes': 85,
        }, headers=hdrs)
        self.assertEqual(r_cnt.status_code, 200)

        r_wt = self.mkt_client.put('/api/v1/marketing/ai/weights', json={'weights': {'like': '1.0000'}}, headers=hdrs)
        self.assertEqual(r_wt.status_code, 200)

    def test_03_internal_attribution_sync_and_roas(self):
        url = '/api/v1/internal/marketing/attribution-sync'
        payload = {
            'order_id': f'ORD-TEST-{self.test_tag}', 'order_no': f'ORD-TEST-{self.test_tag}',
            'campaign_id': self.created_camp_id, 'attributed_revenue': '25000.0000', 'currency': 'YER',
        }
        bad_svc = self.gen_svc_token('measurement-studio', scopes=['atelier:measurements:sync'], audience='marketing-growth')
        self.assertEqual(self.mkt_client.post(url, json=payload, headers={'Authorization': f'Bearer {bad_svc}', 'Idempotency-Key': 'k1'}).status_code, 403)

        good_svc = self.gen_svc_token('erp-core', scopes=['marketing:attribution:sync'], audience='marketing-growth')
        self.assertEqual(self.mkt_client.post(url, json=payload, headers={'Authorization': f'Bearer {good_svc}'}).status_code, 400)

        idem = f"test-attr-{self.test_tag}-1"
        r_ok = self.mkt_client.post(url, json=payload, headers={'Authorization': f'Bearer {good_svc}', 'Idempotency-Key': idem})
        self.assertEqual(r_ok.status_code, 200, r_ok.get_data(as_text=True))
        self.assertTrue(r_ok.get_json()['synced'])
        self.assertEqual(r_ok.get_json()['actual_roas'], '2.50')

        r_dup = self.mkt_client.post(url, json=payload, headers={'Authorization': f'Bearer {good_svc}', 'Idempotency-Key': idem})
        self.assertEqual(r_dup.status_code, 200)
        self.assertTrue(r_dup.get_json()['duplicate'])

        r_conf = self.mkt_client.post(url, json={**payload, 'attributed_revenue': '99999.0000'}, headers={'Authorization': f'Bearer {good_svc}', 'Idempotency-Key': idem})
        self.assertEqual(r_conf.status_code, 409)

    def test_04_fail_open_non_blocking_bridge(self):
        from services.pg.pg_marketing_bridge import notify_marketing_attribution_async
        prev = os.environ.get('MARKETING_SERVICE_URL')
        os.environ['MARKETING_SERVICE_URL'] = 'http://127.0.0.1:59999'
        try:
            t0 = time.monotonic()
            notify_marketing_attribution_async('ORD-FAILOPEN', 'ORD-FAILOPEN', 'CAMP-1', '10000', 'YER')
            self.assertLess(time.monotonic() - t0, 0.5)
        finally:
            if prev is None:
                os.environ.pop('MARKETING_SERVICE_URL', None)
            else:
                os.environ['MARKETING_SERVICE_URL'] = prev


if __name__ == '__main__':
    unittest.main(verbosity=2)
