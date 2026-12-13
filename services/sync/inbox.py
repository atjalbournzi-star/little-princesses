# services/sync/inbox.py
# Cloud-to-Local Safe Inbox Engine: Staging, Idempotent Pull & Summary Queries
# Architectural Standards: Strictly <= 220 lines per file

import json
from services.pg.db_pool import get_db_cursor
from .inbox_transport import default_pull_transport, generate_cloud_ref_id, is_valid_cloud_ref_id
from .outbox import compute_payload_sha256, get_sync_status, resolve_sync_tenant_id, update_node_state

VALID_INBOX_TYPES = frozenset({'draft_order', 'studio_measurement', 'customer_lead'})
VALID_INBOX_STATUSES = frozenset({'PENDING_PULL', 'PULLED', 'APPROVED', 'REJECTED'})


def _insert_inbox_item(cur, tid, ref_id, src_node, rec_type, idem_key, payload, sha256_hex, status):
    cur.execute(
        """
        INSERT INTO public.sync_cloud_inbox
            (cloud_ref_id, tenant_id, source_node_id, record_type, idempotency_key,
             payload_json, payload_sha256, status, pulled_at)
        VALUES (
            %s, %s, %s, %s, %s, %s::jsonb, %s, %s,
            CASE WHEN %s = 'PULLED' THEN CURRENT_TIMESTAMP ELSE NULL END
        )
        ON CONFLICT DO NOTHING
        RETURNING id, cloud_ref_id, source_node_id, record_type, idempotency_key,
                  payload_sha256, status, created_at, pulled_at;
        """,
        (
            ref_id, tid, src_node, rec_type, idem_key,
            json.dumps(payload, ensure_ascii=False, default=str),
            sha256_hex, status, status,
        ),
    )
    row = cur.fetchone()
    if row:
        return {**dict(row), 'inserted': True, 'duplicate': False}
    cur.execute(
        """
        SELECT id, cloud_ref_id, source_node_id, record_type, idempotency_key,
               payload_sha256, status, created_at, pulled_at
        FROM public.sync_cloud_inbox
        WHERE tenant_id = %s AND (idempotency_key = %s OR cloud_ref_id = %s)
        LIMIT 1;
        """,
        (tid, idem_key, ref_id),
    )
    existing = cur.fetchone()
    return {**(dict(existing) if existing else {}), 'inserted': False, 'duplicate': True}


def enqueue_cloud_inbox_item(
    record_type: str,
    payload: dict,
    cloud_ref_id: str = None,
    idempotency_key: str = None,
    source_node_id: str = 'CLOUD-EDGE-01',
    tenant_id: str = None,
    cur=None,
) -> dict:
    """Stages a cloud-originated draft record with strict non-colliding CLD/UUID ID."""
    rec_type = str(record_type or '').strip().lower()
    if rec_type not in VALID_INBOX_TYPES:
        raise ValueError(f"Unsupported cloud inbox record_type: {record_type}")
    ref_id = str(cloud_ref_id or '').strip() or generate_cloud_ref_id(rec_type)
    if not is_valid_cloud_ref_id(ref_id):
        raise ValueError("cloud_ref_id must use non-colliding CLD-... or UUID format")
    tid = resolve_sync_tenant_id(tenant_id)
    body = payload if isinstance(payload, dict) else {'value': payload}
    sha256_hex = compute_payload_sha256(body)
    idem = (str(idempotency_key or '').strip() or f"{rec_type}:{ref_id}")[:128]
    src = (str(source_node_id or 'CLOUD-EDGE-01').strip() or 'CLOUD-EDGE-01')[:64]
    if cur is not None:
        return _insert_inbox_item(cur, tid, ref_id, src, rec_type, idem, body, sha256_hex, 'PENDING_PULL')
    with get_db_cursor(commit=True, tenant_id=tid) as own_cur:
        return _insert_inbox_item(own_cur, tid, ref_id, src, rec_type, idem, body, sha256_hex, 'PENDING_PULL')


def _ingest_remote_items(tid: str, items: list) -> dict:
    pulled, duplicates, rejected = 0, 0, 0
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        for item in (items or []):
            if not isinstance(item, dict):
                rejected += 1
                continue
            rec_type = str(item.get('record_type') or '').strip().lower()
            ref_id = str(item.get('cloud_ref_id') or '').strip()
            body = item.get('payload_json') if isinstance(item.get('payload_json'), dict) else {}
            expected_sha = str(item.get('payload_sha256') or '').strip().lower()
            actual_sha = compute_payload_sha256(body)
            if rec_type not in VALID_INBOX_TYPES or not is_valid_cloud_ref_id(ref_id):
                rejected += 1
                continue
            if expected_sha and expected_sha != actual_sha:
                rejected += 1
                continue
            idem = (str(item.get('idempotency_key') or '').strip() or f"{rec_type}:{ref_id}")[:128]
            src = (str(item.get('source_node_id') or 'CLOUD-EDGE-01').strip() or 'CLOUD-EDGE-01')[:64]
            res = _insert_inbox_item(cur, tid, ref_id, src, rec_type, idem, body, actual_sha, 'PULLED')
            if res['inserted']:
                pulled += 1
            else:
                duplicates += 1
    return {'mode': 'remote', 'online': True, 'pulled': pulled, 'duplicates_skipped': duplicates, 'rejected': rejected}


def pull_cloud_inbox(tenant_id: str = None, batch_size: int = 25, pull_transport_fn=None) -> dict:
    """Idempotently pulls cloud drafts into local review queue (remote transport or local staging)."""
    tid = resolve_sync_tenant_id(tenant_id)
    lim = max(1, min(int(batch_size or 25), 100))
    try:
        remote_items = pull_transport_fn(tid, lim) if pull_transport_fn is not None else default_pull_transport(tid, lim)
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        update_node_state(is_online=False, synced=False, last_error=err, tenant_id=tid)
        return {'mode': 'remote', 'online': False, 'pulled': 0, 'duplicates_skipped': 0, 'rejected': 0, 'last_error': err}

    if remote_items is not None:
        res = _ingest_remote_items(tid, remote_items)
        update_node_state(is_online=True, synced=res['pulled'] > 0, last_error=None, tenant_id=tid)
        return res

    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            """
            WITH picked AS (
                SELECT id FROM public.sync_cloud_inbox
                WHERE tenant_id = %s AND status = 'PENDING_PULL'
                ORDER BY id ASC
                LIMIT %s
                FOR UPDATE SKIP LOCKED
            )
            UPDATE public.sync_cloud_inbox i
            SET status = 'PULLED', pulled_at = CURRENT_TIMESTAMP
            FROM picked
            WHERE i.id = picked.id
            RETURNING i.id, i.cloud_ref_id, i.record_type, i.status, i.pulled_at;
            """,
            (tid, lim),
        )
        rows = [dict(r) for r in cur.fetchall()]
    update_node_state(is_online=True, synced=bool(rows), last_error=None, tenant_id=tid)
    return {'mode': 'staging', 'online': True, 'pulled': len(rows), 'duplicates_skipped': 0, 'rejected': 0, 'items': rows}


def list_cloud_inbox(status: str = None, record_type: str = None, limit: int = 50, tenant_id: str = None) -> list:
    tid = resolve_sync_tenant_id(tenant_id)
    lim = max(1, min(int(limit or 50), 200))
    st = str(status or '').strip().upper()
    rt = str(record_type or '').strip().lower()
    if st and st not in VALID_INBOX_STATUSES:
        raise ValueError(f"Invalid inbox status filter: {status}")
    if rt and rt not in VALID_INBOX_TYPES:
        raise ValueError(f"Invalid inbox record_type filter: {record_type}")
    clauses, params = ["tenant_id = %s"], [tid]
    if st:
        clauses.append("status = %s")
        params.append(st)
    if rt:
        clauses.append("record_type = %s")
        params.append(rt)
    params.append(lim)
    where_sql = " AND ".join(clauses)
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute(
            f"""
            SELECT id, cloud_ref_id, source_node_id, record_type, idempotency_key,
                   payload_json, payload_sha256, status, local_entity_type, local_entity_id,
                   reviewed_by, review_note, created_at, pulled_at, reviewed_at
            FROM public.sync_cloud_inbox
            WHERE {where_sql}
            ORDER BY id DESC LIMIT %s;
            """,  # nosec B608
            tuple(params),
        )
        return [dict(r) for r in cur.fetchall()]


def get_inbox_summary(tenant_id: str = None) -> dict:
    tid = resolve_sync_tenant_id(tenant_id)
    counts = {s: 0 for s in ('PENDING_PULL', 'PULLED', 'APPROVED', 'REJECTED')}
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute(
            "SELECT status, COUNT(*) AS c FROM public.sync_cloud_inbox WHERE tenant_id = %s GROUP BY status;",
            (tid,),
        )
        for row in cur.fetchall():
            counts[row['status']] = int(row['c'])
    return {
        'inbox_counts': counts,
        'inbox_unpulled_total': counts['PENDING_PULL'],
        'inbox_ready_for_review': counts['PULLED'],
        'inbox_pending_total': counts['PENDING_PULL'] + counts['PULLED'],
    }


def get_full_sync_status(tenant_id: str = None) -> dict:
    base = get_sync_status(tenant_id=tenant_id)
    try:
        base.update(get_inbox_summary(tenant_id=base['tenant_id']))
    except Exception:
        base.update({
            'inbox_counts': {'PENDING_PULL': 0, 'PULLED': 0, 'APPROVED': 0, 'REJECTED': 0},
            'inbox_unpulled_total': 0, 'inbox_ready_for_review': 0, 'inbox_pending_total': 0,
        })
    return base