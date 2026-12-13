# tests/audit/test_sync_cloud_inbox.py
# SYNC2: Cloud-to-Local Safe Inbox, Non-Colliding CLD/UUID Refs, Idempotent Pull, RLS & RBAC
# Architectural Standards: Strictly <= 220 lines per file

import os
import uuid
from services.pg.db_pool import get_db_cursor
from services.security import generate_auth_token
from services.security.tenant_context import tenant_scope
from services.sync import (
    InboxConflictError,
    approve_cloud_inbox_item,
    compute_payload_sha256,
    enqueue_cloud_inbox_item,
    get_full_sync_status,
    get_node_id,
    list_cloud_inbox,
    pull_cloud_inbox,
    reject_cloud_inbox_item,
)


def _cleanup_inbox_rows(tenant_ids, cloud_refs, idem_keys):
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        if cloud_refs:
            cur.execute("DELETE FROM public.sync_cloud_inbox WHERE cloud_ref_id = ANY(%s);", (list(cloud_refs),))
        if idem_keys:
            cur.execute("DELETE FROM public.sync_cloud_inbox WHERE idempotency_key = ANY(%s);", (list(idem_keys),))
        if tenant_ids:
            cur.execute(
                "DELETE FROM public.sync_node_state WHERE tenant_id = ANY(%s) AND node_id = %s;",
                (list(tenant_ids), get_node_id()),
            )


def _assert_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f"Expected {exc_type.__name__} to be raised")


def run_sync2_cloud_inbox_pull_and_isolation():
    tid = os.environ.get('DEFAULT_TENANT_ID', 'TENANT-01').strip() or 'TENANT-01'
    ref_ord = f"CLD-ORD-{uuid.uuid4().hex[:10].upper()}"
    ref_std = str(uuid.uuid4())
    ref_lead = f"CLD-CUS-{uuid.uuid4().hex[:10].upper()}"
    ref_rem1 = f"CLD-ORD-{uuid.uuid4().hex[:10].upper()}"
    ref_rem2 = str(uuid.uuid4())
    cloud_refs = [ref_ord, ref_std, ref_lead, ref_rem1, ref_rem2]
    idem_keys = ['sync2-ord-1', 'sync2-std-1', 'sync2-lead-1', 'sync2-rem-1', 'sync2-rem-2']

    try:
        with tenant_scope(tid):
            # 1. Reject colliding local IDs & disallowed record types
            _assert_raises(ValueError, enqueue_cloud_inbox_item, 'draft_order', {'x': 1}, cloud_ref_id='ORD-2026-0001', tenant_id=tid)
            _assert_raises(ValueError, enqueue_cloud_inbox_item, 'journal_entry', {'x': 1}, cloud_ref_id=ref_ord, tenant_id=tid)

            # 2. Enqueue allowed types with CLD-... and UUID refs + idempotent dedup
            r1 = enqueue_cloud_inbox_item(
                'draft_order', {'customer_name': 'سارة', 'total_yer': '32000.0000'},
                cloud_ref_id=ref_ord, idempotency_key='sync2-ord-1', tenant_id=tid,
            )
            r1_dup = enqueue_cloud_inbox_item(
                'draft_order', {'customer_name': 'سارة', 'total_yer': '32000.0000'},
                cloud_ref_id=ref_ord, idempotency_key='sync2-ord-1', tenant_id=tid,
            )
            r2 = enqueue_cloud_inbox_item(
                'studio_measurement', {'customer_name': 'ريم', 'chest_cm': '64.5'},
                cloud_ref_id=ref_std, idempotency_key='sync2-std-1', tenant_id=tid,
            )
            r3 = enqueue_cloud_inbox_item(
                'customer_lead', {'customer_name': 'نورة', 'phone': '777000111'},
                cloud_ref_id=ref_lead, idempotency_key='sync2-lead-1', tenant_id=tid,
            )
            assert r1['inserted'] and r2['inserted'] and r3['inserted'], "Initial inbox inserts must succeed"
            assert r1_dup['inserted'] is False and r1_dup['duplicate'] is True, "Duplicate inbox ref must be ignored"

        # 3. Cross-tenant RLS isolation proof
        with tenant_scope('TENANT-ISOLATION-PROBE'):
            leaked = list_cloud_inbox(limit=50, tenant_id='TENANT-ISOLATION-PROBE')
            assert len(leaked) == 0, f"RLS breach: foreign tenant saw {len(leaked)} inbox records"

        with tenant_scope(tid):
            # 4. Staging pull transitions PENDING_PULL -> PULLED idempotently
            p_stage1 = pull_cloud_inbox(tenant_id=tid, batch_size=25)
            assert p_stage1['online'] is True and p_stage1['pulled'] == 3, f"Unexpected stage pull: {p_stage1}"
            p_stage2 = pull_cloud_inbox(tenant_id=tid, batch_size=25)
            assert p_stage2['pulled'] == 0, f"Second staging pull must be idempotent: {p_stage2}"

            # 5. Remote pull transport: idempotency + SHA-256 tamper guard + offline safety
            rem_payload = {'customer_name': 'مها', 'total_yer': '45000.0000'}
            rem_batch = [
                {
                    'cloud_ref_id': ref_rem1,
                    'record_type': 'draft_order',
                    'idempotency_key': 'sync2-rem-1',
                    'payload_json': rem_payload,
                    'payload_sha256': compute_payload_sha256(rem_payload),
                },
                {
                    'cloud_ref_id': ref_rem2,
                    'record_type': 'customer_lead',
                    'idempotency_key': 'sync2-rem-2',
                    'payload_json': {'customer_name': 'تالة', 'phone': '771112223'},
                    'payload_sha256': '0' * 64,  # tampered checksum -> must be rejected
                },
                {
                    'cloud_ref_id': 'ORD-COLLIDE-99',  # invalid local ref -> must be rejected
                    'record_type': 'draft_order',
                    'idempotency_key': 'sync2-rem-bad',
                    'payload_json': {'x': 1},
                },
            ]
            p_rem1 = pull_cloud_inbox(tenant_id=tid, pull_transport_fn=lambda _t, _l: rem_batch)
            assert p_rem1['online'] is True and p_rem1['pulled'] == 1 and p_rem1['rejected'] == 2, f"Bad remote pull: {p_rem1}"
            p_rem2 = pull_cloud_inbox(tenant_id=tid, pull_transport_fn=lambda _t, _l: rem_batch)
            assert p_rem2['pulled'] == 0 and p_rem2['duplicates_skipped'] == 1 and p_rem2['rejected'] == 2, f"Remote replay broken: {p_rem2}"

            def _offline_pull(_t, _l):
                raise ConnectionError("Simulated cloud inbox unreachable")

            p_off = pull_cloud_inbox(tenant_id=tid, pull_transport_fn=_offline_pull)
            assert p_off['online'] is False and p_off['pulled'] == 0

            # 6. Single-point local approval & rejection + double-finalize guard
            approved = approve_cloud_inbox_item(r1['id'], reviewed_by='admin', review_note='معتمد محلياً', tenant_id=tid)
            assert approved['status'] == 'APPROVED' and str(approved['local_entity_id']).startswith('LOC-ORD-')
            _assert_raises(InboxConflictError, approve_cloud_inbox_item, r1['id'], reviewed_by='admin', tenant_id=tid)
            rejected = reject_cloud_inbox_item(r3['id'], reviewed_by='admin', review_note='مكرر', tenant_id=tid)
            assert rejected['status'] == 'REJECTED'

            st = get_full_sync_status(tenant_id=tid)
            assert st['inbox_counts']['APPROVED'] == 1 and st['inbox_counts']['REJECTED'] == 1
            assert st['inbox_ready_for_review'] == 2 and st['inbox_pending_total'] == 2

        # 7. HTTP API RBAC & contract verification
        from app import app as flask_app
        client = flask_app.test_client()
        assert client.get('/api/v1/sync/inbox').status_code == 401
        tok_entry = generate_auth_token({'id': 'USR-000004', 'username': 'cashier', 'role': 'data_entry', 'tenant_id': tid})
        hdr_entry = {'Authorization': f'Bearer {tok_entry}', 'X-Tenant-ID': tid}
        assert client.get('/api/v1/sync/inbox', headers=hdr_entry).status_code == 403
        assert client.post('/api/v1/sync/pull', headers=hdr_entry, json={}).status_code == 403
        assert client.post(f"/api/v1/sync/inbox/{r2['id']}/approve", headers=hdr_entry, json={}).status_code == 403

        tok_admin = generate_auth_token({'id': 'USR-000001', 'username': 'admin', 'role': 'admin', 'tenant_id': tid})
        hdr_admin = {'Authorization': f'Bearer {tok_admin}', 'X-Tenant-ID': tid}
        res_st = client.get('/api/v1/sync/status', headers=hdr_admin)
        assert res_st.status_code == 200 and res_st.get_json()['inbox_pending_total'] == 2
        res_list = client.get('/api/v1/sync/inbox?status=PULLED', headers=hdr_admin)
        assert res_list.status_code == 200 and res_list.get_json()['count'] == 2
        res_app = client.post(f"/api/v1/sync/inbox/{r2['id']}/approve", headers=hdr_admin, json={'review_note': 'OK'})
        assert res_app.status_code == 200 and res_app.get_json()['status'] == 'APPROVED'
        res_dup_app = client.post(f"/api/v1/sync/inbox/{r2['id']}/approve", headers=hdr_admin, json={})
        assert res_dup_app.status_code == 409

        return "non_colliding_refs=OK, rls_isolated=OK, idempotent_pull=OK, tamper_rejected=2, approve_conflict_409=OK, rbac=OK"
    finally:
        _cleanup_inbox_rows([tid], cloud_refs, idem_keys)