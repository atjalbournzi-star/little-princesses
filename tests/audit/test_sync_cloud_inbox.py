# tests/audit/test_sync_cloud_inbox.py
# SYNC2: Cloud-to-Local Safe Inbox, Auto-Pull Worker, Official Materialization, RLS & RBAC
# Architectural Standards: Strictly <= 220 lines per file

import os
import uuid
from services.pg.db_pool import get_db_cursor, today_str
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
    run_full_sync_cycle,
)


def _unlock_period_temp(period_key: str):
    """Temporarily unlocks a fiscal period locked by earlier suite tests (e.g., R2) and returns its snapshot."""
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute(
            "SELECT period_key, is_locked, locked_by, locked_at, notes FROM public.fiscal_periods WHERE period_key = %s;",
            (period_key,),
        )
        row = cur.fetchone()
        if row and row['is_locked']:
            cur.execute(
                "UPDATE public.fiscal_periods SET is_locked = FALSE, locked_by = NULL, locked_at = NULL WHERE period_key = %s;",
                (period_key,),
            )
            return dict(row)
    return None


def _cleanup_sync2(tenant_ids, cloud_refs, idem_keys, studio_ids, saved_period):
    """Cleans non-operational sync/studio tables & restores any temporarily unlocked fiscal period."""
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        for sid in (studio_ids or []):
            cur.execute("DELETE FROM studio.garment_measurements_studio WHERE id::text = %s;", (sid,))
        if cloud_refs:
            cur.execute("DELETE FROM public.sync_cloud_inbox WHERE cloud_ref_id = ANY(%s);", (list(cloud_refs),))
        if idem_keys:
            cur.execute("DELETE FROM public.sync_cloud_inbox WHERE idempotency_key = ANY(%s);", (list(idem_keys),))
        if tenant_ids:
            cur.execute(
                "DELETE FROM public.sync_node_state WHERE tenant_id = ANY(%s) AND node_id = %s;",
                (list(tenant_ids), get_node_id()),
            )
        if saved_period:
            cur.execute(
                "UPDATE public.fiscal_periods SET is_locked = %s, locked_by = %s, locked_at = %s, notes = %s WHERE period_key = %s;",
                (saved_period['is_locked'], saved_period['locked_by'], saved_period['locked_at'], saved_period['notes'], saved_period['period_key']),
            )


def _assert_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f"Expected {exc_type.__name__} to be raised")


def _unique_phone(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().int % 1000000:06d}"


def run_sync2_cloud_inbox_pull_and_isolation():
    tid = os.environ.get('DEFAULT_TENANT_ID', 'TENANT-01').strip() or 'TENANT-01'
    ref_ord = f"CLD-ORD-{uuid.uuid4().hex[:10].upper()}"
    ref_std = str(uuid.uuid4())
    ref_lead = f"CLD-CUS-{uuid.uuid4().hex[:10].upper()}"
    ref_rej = f"CLD-CUS-{uuid.uuid4().hex[:10].upper()}"
    ref_rem1 = f"CLD-ORD-{uuid.uuid4().hex[:10].upper()}"
    ref_rem2 = str(uuid.uuid4())
    cloud_refs = [ref_ord, ref_std, ref_lead, ref_rej, ref_rem1, ref_rem2]
    idem_keys = ['sync2-ord-1', 'sync2-std-1', 'sync2-lead-1', 'sync2-rej-1', 'sync2-rem-1', 'sync2-rem-2']
    studio_ids = []
    ph_ord, ph_lead, ph_rej = _unique_phone('771'), _unique_phone('772'), _unique_phone('773')
    saved_period = _unlock_period_temp(today_str()[:7])

    try:
        with tenant_scope(tid):
            _assert_raises(ValueError, enqueue_cloud_inbox_item, 'draft_order', {'x': 1}, cloud_ref_id='ORD-2026-0001', tenant_id=tid)
            _assert_raises(ValueError, enqueue_cloud_inbox_item, 'journal_entry', {'x': 1}, cloud_ref_id=ref_ord, tenant_id=tid)

            r1 = enqueue_cloud_inbox_item(
                'draft_order',
                {'customer_name': 'سارة الفلاح', 'phone': ph_ord, 'model_name': 'فستان أميرات', 'total_yer': '32000.0000'},
                cloud_ref_id=ref_ord, idempotency_key='sync2-ord-1', tenant_id=tid,
            )
            r1_dup = enqueue_cloud_inbox_item(
                'draft_order',
                {'customer_name': 'سارة الفلاح', 'phone': ph_ord, 'model_name': 'فستان أميرات', 'total_yer': '32000.0000'},
                cloud_ref_id=ref_ord, idempotency_key='sync2-ord-1', tenant_id=tid,
            )
            r2 = enqueue_cloud_inbox_item(
                'studio_measurement',
                {'customer_name': 'ريم سحابي', 'preferred_unit': 'cm', 'measurements_data': [{'key': 'chest', 'cm': '64.5'}]},
                cloud_ref_id=ref_std, idempotency_key='sync2-std-1', tenant_id=tid,
            )
            r3 = enqueue_cloud_inbox_item(
                'customer_lead',
                {'customer_name': 'نورة السحابي', 'phone': ph_lead, 'city': 'صنعاء'},
                cloud_ref_id=ref_lead, idempotency_key='sync2-lead-1', tenant_id=tid,
            )
            r4 = enqueue_cloud_inbox_item(
                'customer_lead',
                {'customer_name': 'عميل مرفوض', 'phone': ph_rej},
                cloud_ref_id=ref_rej, idempotency_key='sync2-rej-1', tenant_id=tid,
            )
            assert r1['inserted'] and r2['inserted'] and r3['inserted'] and r4['inserted']
            assert r1_dup['inserted'] is False and r1_dup['duplicate'] is True

        with tenant_scope('TENANT-ISOLATION-PROBE'):
            assert len(list_cloud_inbox(limit=50, tenant_id='TENANT-ISOLATION-PROBE')) == 0

        with tenant_scope(tid):
            full_1 = run_full_sync_cycle(tenant_id=tid, batch_size=25)
            assert full_1['online'] is True and full_1['pulled'] == 4, f"Unexpected full sync pull: {full_1}"
            full_2 = run_full_sync_cycle(tenant_id=tid, batch_size=25)
            assert full_2['pulled'] == 0 and full_2['skipped_idle'] is True

            rem_payload = {'customer_name': 'مها', 'total_yer': '45000.0000'}
            rem_batch = [
                {
                    'cloud_ref_id': ref_rem1, 'record_type': 'draft_order', 'idempotency_key': 'sync2-rem-1',
                    'payload_json': rem_payload, 'payload_sha256': compute_payload_sha256(rem_payload),
                },
                {
                    'cloud_ref_id': ref_rem2, 'record_type': 'customer_lead', 'idempotency_key': 'sync2-rem-2',
                    'payload_json': {'customer_name': 'تالة', 'phone': '771112223'}, 'payload_sha256': '0' * 64,
                },
                {
                    'cloud_ref_id': 'ORD-COLLIDE-99', 'record_type': 'draft_order',
                    'idempotency_key': 'sync2-rem-bad', 'payload_json': {'x': 1},
                },
            ]
            p_rem1 = pull_cloud_inbox(tenant_id=tid, pull_transport_fn=lambda _t, _l: rem_batch)
            assert p_rem1['online'] is True and p_rem1['pulled'] == 1 and p_rem1['rejected'] == 2
            p_rem2 = pull_cloud_inbox(tenant_id=tid, pull_transport_fn=lambda _t, _l: rem_batch)
            assert p_rem2['pulled'] == 0 and p_rem2['duplicates_skipped'] == 1 and p_rem2['rejected'] == 2

            def _offline_pull(_t, _l):
                raise ConnectionError("Simulated cloud inbox unreachable")

            assert pull_cloud_inbox(tenant_id=tid, pull_transport_fn=_offline_pull)['online'] is False

            app_ord = approve_cloud_inbox_item(r1['id'], reviewed_by='admin', review_note='اعتماد طلب', tenant_id=tid)
            assert app_ord['status'] == 'APPROVED' and str(app_ord['local_entity_id']).startswith('ORD-')

            app_cus = approve_cloud_inbox_item(r3['id'], reviewed_by='admin', review_note='اعتماد عميل', tenant_id=tid)
            assert app_cus['status'] == 'APPROVED' and str(app_cus['local_entity_id']).startswith('CUST-')

            with get_db_cursor(commit=False, tenant_id=tid) as cur:
                cur.execute("SELECT id FROM public.orders WHERE order_no = %s;", (app_ord['local_entity_id'],))
                assert cur.fetchone() is not None, "Approved draft_order was not materialized in public.orders"
                cur.execute("SELECT id FROM public.customers WHERE id = %s;", (app_cus['local_entity_id'],))
                assert cur.fetchone() is not None, "Approved customer_lead was not materialized in public.customers"

            _assert_raises(InboxConflictError, approve_cloud_inbox_item, r1['id'], reviewed_by='admin', tenant_id=tid)
            rej = reject_cloud_inbox_item(r4['id'], reviewed_by='admin', review_note='مكرر', tenant_id=tid)
            assert rej['status'] == 'REJECTED'

            st = get_full_sync_status(tenant_id=tid)
            assert st['inbox_counts']['APPROVED'] == 2 and st['inbox_counts']['REJECTED'] == 1 and st['inbox_pending_total'] == 2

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
        res_app = client.post(f"/api/v1/sync/inbox/{r2['id']}/approve", headers=hdr_admin, json={'review_note': 'OK'})
        assert res_app.status_code == 200 and res_app.get_json()['status'] == 'APPROVED'
        studio_ids.append(res_app.get_json()['local_entity_id'])
        assert client.post(f"/api/v1/sync/inbox/{r2['id']}/approve", headers=hdr_admin, json={}).status_code == 409

        return "autopull=OK, materialize(ORD+CUST+STUDIO)=OK, rls_isolated=OK, conflict_409=OK, rbac=OK"
    finally:
        _cleanup_sync2([tid], cloud_refs, idem_keys, studio_ids, saved_period)