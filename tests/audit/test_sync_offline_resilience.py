# tests/audit/test_sync_offline_resilience.py
# SYNC1: Local-First Offline Outbox, Hybrid Media, Backoff, Idempotent Replay, RLS & API RBAC
# Architectural Standards: Strictly <= 220 lines per file

import base64
import os
import tempfile
from erp_core.shared.object_storage import StorageUploadError, resolve_safe_local_path, upload_base64_image
from services.pg.db_pool import get_db_cursor
from services.security import generate_auth_token
from services.security.tenant_context import tenant_scope
from services.sync import (
    enqueue_media_upload,
    enqueue_outbox_event,
    get_node_id,
    get_sync_status,
    ingest_sync_batch,
    list_outbox_events,
    retry_failed_events,
    run_sync_cycle,
)


def _cleanup_sync_tables(tenant_ids, idem_keys):
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        if idem_keys:
            cur.execute("DELETE FROM public.sync_outbox WHERE idempotency_key = ANY(%s);", (list(idem_keys),))
            cur.execute("DELETE FROM public.sync_applied_events WHERE idempotency_key = ANY(%s);", (list(idem_keys),))
        if tenant_ids:
            cur.execute(
                "DELETE FROM public.sync_node_state WHERE tenant_id = ANY(%s) AND node_id = %s;",
                (list(tenant_ids), get_node_id()),
            )


def run_sync1_offline_outbox_resilience():
    tid = os.environ.get('DEFAULT_TENANT_ID', 'TENANT-01').strip() or 'TENANT-01'
    idem_keys = []
    png_bytes = b'\x89PNG\r\n\x1a\n' + b'\x00' * 32
    data_uri = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')

    old_env = {k: os.environ.get(k) for k in ('LOCAL_MEDIA_DIR', 'STORAGE_PROVIDER', 'SUPABASE_URL', 'SUPABASE_KEY')}
    with tempfile.TemporaryDirectory() as tmp_dir:
        try:
            os.environ['LOCAL_MEDIA_DIR'] = tmp_dir
            os.environ['STORAGE_PROVIDER'] = 'hybrid'
            os.environ['SUPABASE_URL'] = 'https://offline-drill.invalid'
            os.environ['SUPABASE_KEY'] = 'offline-drill-key'

            # 1. Local-First media save works offline without 503 + enqueues MEDIA_UPLOAD
            up = upload_base64_image(data_uri, 'sync_drill', 'ORD-SYNC1', tenant_id=tid)
            assert up['provider'] == 'hybrid' and up['sync_pending'] is True, f"Expected hybrid pending: {up}"
            assert os.path.isfile(resolve_safe_local_path(up['storage_path'], expected_tenant_id=tid))

            with tenant_scope(tid):
                ev_m = enqueue_media_upload(up['storage_path'], entity_id='ORD-SYNC1', tenant_id=tid)
                ev_1 = enqueue_outbox_event(
                    'order', 'ORD-SYNC1', 'UPSERT', {'order_id': 'ORD-SYNC1', 'total_yer': '25000.0000'},
                    idempotency_key='sync1-ord-001', tenant_id=tid,
                )
                ev_dup = enqueue_outbox_event(
                    'order', 'ORD-SYNC1', 'UPSERT', {'order_id': 'ORD-SYNC1', 'total_yer': '25000.0000'},
                    idempotency_key='sync1-ord-001', tenant_id=tid,
                )
                ev_2 = enqueue_outbox_event(
                    'payment', 'PAY-SYNC1', 'UPSERT', {'payment_id': 'PAY-SYNC1', 'amount_yer': '25000.0000'},
                    idempotency_key='sync1-pay-001', tenant_id=tid,
                )
            assert ev_m['enqueued'] and ev_1['enqueued'] and ev_2['enqueued'], "Initial enqueues must succeed"
            assert ev_dup.get('duplicate') is True and ev_dup['enqueued'] is False, "Duplicate idem key must be ignored"
            idem_keys.extend([ev_m['idempotency_key'], 'sync1-ord-001', 'sync1-pay-001'])

            # 2. Cross-tenant RLS isolation check
            with tenant_scope('TENANT-ISOLATION-PROBE'):
                leaked = list_outbox_events(limit=50, tenant_id='TENANT-ISOLATION-PROBE')
                assert len(leaked) == 0, f"RLS breach: other tenant saw {len(leaked)} outbox rows"

            # 3. Offline cycle: both cloud DB/HTTP & remote media fail -> backoff triggered, zero data loss
            def _offline_transport(_events, _tenant):
                raise ConnectionError("Simulated offline link down")

            def _offline_media(_key, tenant_id=None):
                raise StorageUploadError("Simulated offline media upload", 503)

            with tenant_scope(tid):
                r_off = run_sync_cycle(tenant_id=tid, transport_fn=_offline_transport, media_uploader_fn=_offline_media)
                assert r_off['online'] is False and r_off['synced'] == 0 and r_off['failed'] == 3, f"Unexpected offline cycle: {r_off}"
                st_off = get_sync_status(tenant_id=tid)
                assert st_off['counts']['FAILED'] == 3 and st_off['node_state']['is_online'] is False

                # 4. Connectivity restored -> retry + deterministic sync to cloud ledger
                requeued = retry_failed_events(tenant_id=tid)
                assert requeued == 3, f"Expected 3 requeued, got {requeued}"

                captured_batches = []
                uploaded_media = []

                def _online_transport(batch, target_tid):
                    captured_batches.append(list(batch))
                    return ingest_sync_batch(batch, tenant_id=target_tid)

                def _online_media(key, tenant_id=None):
                    uploaded_media.append((tenant_id, key))
                    return {'uploaded': True, 'storage_path': key}

                r_on = run_sync_cycle(tenant_id=tid, transport_fn=_online_transport, media_uploader_fn=_online_media)
                assert r_on['online'] is True and r_on['synced'] == 3 and r_on['failed'] == 0, f"Unexpected online cycle: {r_on}"
                assert len(uploaded_media) == 1 and uploaded_media[0][1] == up['storage_path']
                st_on = get_sync_status(tenant_id=tid)
                assert st_on['counts']['SYNCED'] == 3 and st_on['pending_total'] == 0 and st_on['node_state']['is_online'] is True

                # 5. Idempotent replay proof (re-sending same batch causes zero duplicate applies)
                assert len(captured_batches) == 1 and len(captured_batches[0]) == 2
                replay = ingest_sync_batch(captured_batches[0], tenant_id=tid)
                assert replay['applied'] == 0 and replay['duplicates_skipped'] == 2 and replay['rejected'] == 0, f"Replay broken: {replay}"

                # 6. Tampered checksum detection proof
                tampered = dict(captured_batches[0][0])
                tampered['idempotency_key'] = 'sync1-tampered-001'
                tampered['payload_sha256'] = '0' * 64
                t_res = ingest_sync_batch([tampered], tenant_id=tid)
                assert t_res['rejected'] == 1 and t_res['applied'] == 0, f"Tampered event was not rejected: {t_res}"

            # 7. HTTP API RBAC & endpoint contract proof
            from app import app as flask_app
            client = flask_app.test_client()
            assert client.get('/api/v1/sync/status').status_code == 401, "Unauthenticated sync status must return 401"
            token = generate_auth_token({'id': 'USR-000001', 'username': 'admin', 'role': 'admin', 'tenant_id': tid})
            hdrs = {'Authorization': f'Bearer {token}', 'X-Tenant-ID': tid}
            resp = client.get('/api/v1/sync/status', headers=hdrs)
            assert resp.status_code == 200 and resp.get_json()['counts']['SYNCED'] == 3
            resp_list = client.get('/api/v1/sync/outbox?status=SYNCED', headers=hdrs)
            assert resp_list.status_code == 200 and resp_list.get_json()['count'] == 3

            return "hybrid_media=OK, offline_backoff=3/3, online_sync=3/3, replay_dedup=2/2, tamper_blocked=1, rls+rbac=OK"
        finally:
            _cleanup_sync_tables([tid], idem_keys)
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
