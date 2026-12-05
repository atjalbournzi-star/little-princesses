# -*- coding: utf-8 -*-
# tests/test_phase3_satellites_and_jwt.py
# Phase 3 Integration Suite: RS256/JWKS, Service JWT + Idempotency, HMAC Webhook & Schema Isolation
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import hmac
import importlib.util
import json
import os
import re
import sys
import unittest
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def _load_module_from_dir(service_dir: str, module_name: str, alias: str):
    orig_path = list(sys.path)
    sys.path.insert(0, service_dir)
    # Clear potentially conflicting sibling module names
    for name in ('config', 'db', 'security', 'storage', 'repository', 'routes', 'routes_marketing', 'routes_social', 'nlp_worker', 'erp_sync_client', 'subpixel_a4_detector'):
        sys.modules.pop(name, None)
    try:
        spec = importlib.util.spec_from_file_location(alias, os.path.join(service_dir, f'{module_name}.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path[:] = orig_path


class TestPhase3SatellitesAndJWT(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from app import app as erp_app
        from services.security.token_auth import generate_auth_token, generate_service_token
        cls.erp_app = erp_app
        cls.erp_client = erp_app.test_client()
        cls.generate_auth_token = staticmethod(generate_auth_token)
        cls.generate_service_token = staticmethod(generate_service_token)

        jwks_resp = cls.erp_client.get('/api/v1/auth/.well-known/jwks.json')
        assert jwks_resp.status_code == 200
        cls.jwks_doc = jwks_resp.get_json()

    def test_01_jwks_endpoint_and_rs256_verification(self):
        """erp-core issues RS256 JWTs and exposes RFC 7517 JWKS for local verification."""
        self.assertIn('keys', self.jwks_doc)
        self.assertGreaterEqual(len(self.jwks_doc['keys']), 1)
        jwk0 = self.jwks_doc['keys'][0]
        self.assertEqual(jwk0['kty'], 'RSA')
        self.assertEqual(jwk0['alg'], 'RS256')
        self.assertTrue(jwk0.get('kid'))

        token = self.generate_auth_token({'id': 'u-admin-1', 'username': 'admin', 'role': 'admin'})
        self.assertEqual(token.count('.'), 2)

        studio_sec = _load_module_from_dir(os.path.join(ROOT, 'services', 'measurement-studio'), 'security', 'studio_sec_test')
        claims = studio_sec.verify_user_jwt(token, jwks_override=self.jwks_doc)
        self.assertIsNotNone(claims)
        self.assertEqual(claims['uid'], 'u-admin-1')
        self.assertEqual(claims['r'], 'admin')

        # Tampered token must be rejected
        tampered = token[:-4] + 'XXXX'
        self.assertIsNone(studio_sec.verify_user_jwt(tampered, jwks_override=self.jwks_doc))

        mkt_sec = _load_module_from_dir(os.path.join(ROOT, 'services', 'marketing-growth'), 'security', 'mkt_sec_test')
        mkt_claims = mkt_sec.verify_user_jwt(token, jwks_override=self.jwks_doc)
        self.assertIsNotNone(mkt_claims)
        self.assertEqual(mkt_claims['u'], 'admin')

    def test_02_measurements_sync_service_jwt_and_idempotency(self):
        """POST /api/v1/internal/atelier/measurements-sync requires Service JWT + Idempotency-Key."""
        url = '/api/v1/internal/atelier/measurements-sync'
        payload = {'order_id': 'ORD-NONEXISTENT-P3', 'session_id': str(uuid.uuid4()), 'measurements_data': [{'label': 'chest', 'cm': 82}]}

        # 1. No token -> 401
        r_no_auth = self.erp_client.post(url, json=payload, headers={'Idempotency-Key': f'p3-noauth-{uuid.uuid4().hex}'})
        self.assertEqual(r_no_auth.status_code, 401)

        # 2. Wrong scope Service JWT -> 403
        bad_svc = self.generate_service_token('marketing-growth', scopes=['marketing:read'])
        r_bad_scope = self.erp_client.post(
            url, json=payload,
            headers={'Authorization': f'Bearer {bad_svc}', 'Idempotency-Key': f'p3-badscope-{uuid.uuid4().hex}'},
        )
        self.assertEqual(r_bad_scope.status_code, 403)

        # 3. Missing Idempotency-Key -> 400
        good_svc = self.generate_service_token('measurement-studio', scopes=['atelier:measurements:sync'])
        r_no_idem = self.erp_client.post(url, json=payload, headers={'Authorization': f'Bearer {good_svc}'})
        self.assertEqual(r_no_idem.status_code, 400)

        # 4. Valid Service JWT + Idempotency-Key -> 200 and idempotent replay
        idem_key = f'p3-sync-{uuid.uuid4().hex}'
        headers = {'Authorization': f'Bearer {good_svc}', 'Idempotency-Key': idem_key, 'X-Correlation-ID': 'corr-p3-001'}
        r_ok = self.erp_client.post(url, json=payload, headers=headers)
        self.assertEqual(r_ok.status_code, 200, r_ok.get_data(as_text=True))
        self.assertTrue(r_ok.get_json().get('synced'))
        self.assertEqual(r_ok.headers.get('X-Correlation-ID'), 'corr-p3-001')

        r_replay = self.erp_client.post(url, json=payload, headers=headers)
        self.assertEqual(r_replay.status_code, 200)
        self.assertEqual(r_replay.get_json().get('session_id'), payload['session_id'])

        # 5. Same Idempotency-Key with mutated payload -> 409 conflict
        r_conflict = self.erp_client.post(url, json={**payload, 'order_id': 'ORD-MUTATED'}, headers=headers)
        self.assertEqual(r_conflict.status_code, 409)

    def test_03_social_webhook_hmac_and_idempotency(self):
        """POST /api/v1/social/webhook enforces HMAC-SHA256 + Idempotency-Key before acceptance."""
        os.environ['WEBHOOK_HMAC_SECRET'] = 'test-p3-hmac-secret-key'
        os.environ['ENABLE_ASYNC_WORKER'] = 'false'
        mkt_app_mod = _load_module_from_dir(os.path.join(ROOT, 'services', 'marketing-growth'), 'app', 'mkt_app_test')
        client = mkt_app_mod.create_app().test_client()

        # Health check
        h = client.get('/api/v1/marketing/health')
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.get_json().get('service'), 'marketing-growth')

        raw_body = json.dumps({'platform': 'WhatsApp Business', 'event_type': 'message', 'text': 'بكم فستان السهرة الوردي؟'}).encode('utf-8')
        valid_sig = 'sha256=' + hmac.new(b'test-p3-hmac-secret-key', raw_body, hashlib.sha256).hexdigest()

        # 1. Missing/Invalid HMAC -> 401
        r_bad_hmac = client.post('/api/v1/social/webhook', data=raw_body, content_type='application/json', headers={'X-Hub-Signature-256': 'sha256=deadbeef', 'Idempotency-Key': f'wh-{uuid.uuid4().hex}'})
        self.assertEqual(r_bad_hmac.status_code, 401)

        # 2. Valid HMAC without Idempotency-Key header -> Wave 6E auto-derives key (202 queued, replay -> 200 duplicate)
        auto_body = json.dumps({'platform': 'WhatsApp Business', 'event_type': 'message', 'msg_id': f'auto-{uuid.uuid4().hex}'}).encode('utf-8')
        auto_sig = 'sha256=' + hmac.new(b'test-p3-hmac-secret-key', auto_body, hashlib.sha256).hexdigest()
        r_auto_1 = client.post('/api/v1/social/webhook', data=auto_body, content_type='application/json', headers={'X-Hub-Signature-256': auto_sig})
        self.assertEqual(r_auto_1.status_code, 202, r_auto_1.get_data(as_text=True))
        self.assertFalse(r_auto_1.get_json().get('duplicate'))
        r_auto_2 = client.post('/api/v1/social/webhook', data=auto_body, content_type='application/json', headers={'X-Hub-Signature-256': auto_sig})
        self.assertEqual(r_auto_2.status_code, 200)
        self.assertTrue(r_auto_2.get_json().get('duplicate'))

        # 3. Valid HMAC + Idempotency-Key -> 202 queued, replay -> 200 duplicate
        wh_idem = f'wh-p3-{uuid.uuid4().hex}'
        r_acc = client.post('/api/v1/social/webhook', data=raw_body, content_type='application/json', headers={'X-Hub-Signature-256': valid_sig, 'Idempotency-Key': wh_idem})
        self.assertEqual(r_acc.status_code, 202, r_acc.get_data(as_text=True))
        self.assertFalse(r_acc.get_json().get('duplicate'))

        r_dup = client.post('/api/v1/social/webhook', data=raw_body, content_type='application/json', headers={'X-Hub-Signature-256': valid_sig, 'Idempotency-Key': wh_idem})
        self.assertEqual(r_dup.status_code, 200)
        self.assertTrue(r_dup.get_json().get('duplicate'))

    def test_04_studio_health_and_dual_read_storage(self):
        """measurement-studio exposes /api/v1/studio/health and supports Object Storage Dual-Read."""
        studio_app_mod = _load_module_from_dir(os.path.join(ROOT, 'services', 'measurement-studio'), 'app', 'studio_app_test')
        client = studio_app_mod.create_app().test_client()
        h = client.get('/api/v1/studio/health')
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.get_json().get('service'), 'measurement-studio')

        storage_mod = _load_module_from_dir(os.path.join(ROOT, 'services', 'measurement-studio'), 'storage', 'studio_storage_test')
        r1 = storage_mod.apply_dual_read({'image_url': '/api/v1/studio/media/a.png', 'image_data': 'data:image/png;base64,AAA'})
        self.assertEqual(r1['resolved_image_url'], '/api/v1/studio/media/a.png')
        r2 = storage_mod.apply_dual_read({'image_url': '', 'image_data': 'data:image/png;base64,LEGACY'})
        self.assertEqual(r2['resolved_image_url'], 'data:image/png;base64,LEGACY')

    def test_05_static_schema_isolation_invariants(self):
        """Verify ZERO UPDATE production_orders in measurement-studio & ZERO LEFT JOIN products/customers in marketing-growth."""
        studio_dir = os.path.join(ROOT, 'services', 'measurement-studio')
        for fname in os.listdir(studio_dir):
            if fname.endswith('.py'):
                with open(os.path.join(studio_dir, fname), 'r', encoding='utf-8') as f:
                    src = f.read()
                self.assertIsNone(
                    re.search(r'UPDATE\s+(?:public\.)?production_orders\b', src, re.IGNORECASE),
                    f'Direct UPDATE production_orders found in measurement-studio/{fname}',
                )

        mkt_dir = os.path.join(ROOT, 'services', 'marketing-growth')
        for fname in os.listdir(mkt_dir):
            if fname.endswith('.py'):
                with open(os.path.join(mkt_dir, fname), 'r', encoding='utf-8') as f:
                    src = f.read()
                self.assertIsNone(
                    re.search(r'JOIN\s+(?:public\.)?(products|customers)\b', src, re.IGNORECASE),
                    f'Forbidden JOIN on products/customers found in marketing-growth/{fname}',
                )


if __name__ == '__main__':
    unittest.main(verbosity=2)
