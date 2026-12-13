# services/sync/outbox.py
# Deterministic Local-First Outbox & Node Sync State Store (RLS-Isolated)
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import json
import os
import uuid
from services.pg.db_pool import get_db_cursor
from services.security.tenant_context import get_current_tenant_id, is_valid_tenant_id

VALID_OPERATIONS = frozenset({'UPSERT', 'DELETE', 'MEDIA_UPLOAD', 'SNAPSHOT'})
VALID_STATUSES = frozenset({'PENDING', 'IN_FLIGHT', 'SYNCED', 'FAILED', 'DEAD_LETTER'})


def resolve_sync_tenant_id(tenant_id=None) -> str:
    tid = get_current_tenant_id(explicit=tenant_id)
    if not is_valid_tenant_id(tid):
        raise ValueError('Valid tenant_id is required for sync operations')
    return tid


def get_node_id() -> str:
    return (os.environ.get('SYNC_NODE_ID') or 'LOCAL-NODE-01').strip()[:64] or 'LOCAL-NODE-01'


def get_node_role() -> str:
    role = (os.environ.get('NODE_ROLE') or 'local').strip().lower()
    return role if role in ('local', 'cloud') else 'local'


def compute_payload_sha256(payload: dict) -> str:
    canonical = json.dumps(payload or {}, sort_keys=True, ensure_ascii=False, separators=(',', ':'), default=str)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def _exec_enqueue(cur, tid, entity_type, entity_id, op, idem_key, payload, sha256_hex, max_attempts):
    event_id = f"EVT-{uuid.uuid4().hex[:24].upper()}"
    cur.execute(
        """
        INSERT INTO public.sync_outbox
            (event_id, tenant_id, node_id, entity_type, entity_id, operation,
             idempotency_key, payload_json, payload_sha256, status, max_attempts)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, 'PENDING', %s)
        ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
        RETURNING id, event_id, idempotency_key, status, payload_sha256, created_at;
        """,
        (
            event_id, tid, get_node_id(), entity_type, str(entity_id), op,
            idem_key, json.dumps(payload, ensure_ascii=False, default=str),
            sha256_hex, max(1, int(max_attempts)),
        ),
    )
    row = cur.fetchone()
    if row:
        return {**dict(row), 'enqueued': True}
    cur.execute(
        """
        SELECT id, event_id, idempotency_key, status, payload_sha256, created_at
        FROM public.sync_outbox
        WHERE tenant_id = %s AND idempotency_key = %s;
        """,
        (tid, idem_key),
    )
    existing = cur.fetchone()
    return {**(dict(existing) if existing else {}), 'enqueued': False, 'duplicate': True}


def enqueue_outbox_event(
    entity_type: str,
    entity_id: str,
    operation: str,
    payload: dict,
    idempotency_key: str = None,
    tenant_id: str = None,
    cur=None,
    max_attempts: int = 8,
) -> dict:
    """Records a deterministic, idempotent sync event inside the caller's or own transaction."""
    op = str(operation or '').strip().upper()
    if op not in VALID_OPERATIONS:
        raise ValueError(f"Unsupported outbox operation: {operation}")
    etype = str(entity_type or '').strip()[:64]
    eid = str(entity_id or '').strip()[:128]
    if not etype or not eid:
        raise ValueError("entity_type and entity_id are required")
    tid = resolve_sync_tenant_id(tenant_id)
    body = payload if isinstance(payload, dict) else {'value': payload}
    sha256_hex = compute_payload_sha256(body)
    idem = (str(idempotency_key or '').strip() or f"{etype}:{eid}:{op}:{sha256_hex[:16]}")[:128]
    if cur is not None:
        return _exec_enqueue(cur, tid, etype, eid, op, idem, body, sha256_hex, max_attempts)
    with get_db_cursor(commit=True, tenant_id=tid) as own_cur:
        return _exec_enqueue(own_cur, tid, etype, eid, op, idem, body, sha256_hex, max_attempts)


def enqueue_media_upload(storage_key: str, entity_id: str = None, tenant_id: str = None, cur=None) -> dict:
    key = str(storage_key or '').strip()
    if not key:
        raise ValueError("storage_key is required for media sync")
    eid = str(entity_id or key)[:128]
    return enqueue_outbox_event(
        entity_type='media',
        entity_id=eid,
        operation='MEDIA_UPLOAD',
        payload={'storage_key': key},
        idempotency_key=f"media:{key}"[:128],
        tenant_id=tenant_id,
        cur=cur,
    )


def update_node_state(is_online: bool, synced: bool = False, last_error: str = None, tenant_id: str = None) -> dict:
    tid = resolve_sync_tenant_id(tenant_id)
    node_id = get_node_id()
    role = get_node_role()
    err_txt = str(last_error)[:500] if last_error else None
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            """
            INSERT INTO public.sync_node_state
                (tenant_id, node_id, node_role, is_online, last_online_at, last_sync_at, last_error, updated_at)
            VALUES (
                %s, %s, %s, %s,
                CASE WHEN %s THEN CURRENT_TIMESTAMP ELSE NULL END,
                CASE WHEN %s THEN CURRENT_TIMESTAMP ELSE NULL END,
                %s, CURRENT_TIMESTAMP
            )
            ON CONFLICT (tenant_id, node_id) DO UPDATE SET
                node_role = EXCLUDED.node_role,
                is_online = EXCLUDED.is_online,
                last_online_at = CASE WHEN EXCLUDED.is_online THEN CURRENT_TIMESTAMP ELSE public.sync_node_state.last_online_at END,
                last_sync_at = CASE WHEN %s THEN CURRENT_TIMESTAMP ELSE public.sync_node_state.last_sync_at END,
                last_error = EXCLUDED.last_error,
                updated_at = CURRENT_TIMESTAMP
            RETURNING tenant_id, node_id, node_role, is_online, last_online_at, last_sync_at, last_error, updated_at;
            """,
            (tid, node_id, role, bool(is_online), bool(is_online), bool(synced), err_txt, bool(synced)),
        )
        return dict(cur.fetchone())


def list_outbox_events(status: str = None, limit: int = 50, tenant_id: str = None) -> list:
    tid = resolve_sync_tenant_id(tenant_id)
    lim = max(1, min(int(limit or 50), 200))
    st = str(status or '').strip().upper()
    if st and st not in VALID_STATUSES:
        raise ValueError(f"Invalid outbox status filter: {status}")
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        if st:
            cur.execute(
                """
                SELECT id, event_id, node_id, entity_type, entity_id, operation, idempotency_key,
                       payload_sha256, status, attempts, max_attempts, next_retry_at, last_error,
                       created_at, synced_at
                FROM public.sync_outbox
                WHERE tenant_id = %s AND status = %s
                ORDER BY id DESC LIMIT %s;
                """,
                (tid, st, lim),
            )
        else:
            cur.execute(
                """
                SELECT id, event_id, node_id, entity_type, entity_id, operation, idempotency_key,
                       payload_sha256, status, attempts, max_attempts, next_retry_at, last_error,
                       created_at, synced_at
                FROM public.sync_outbox
                WHERE tenant_id = %s
                ORDER BY id DESC LIMIT %s;
                """,
                (tid, lim),
            )
        return [dict(r) for r in cur.fetchall()]


def retry_failed_events(tenant_id: str = None) -> int:
    tid = resolve_sync_tenant_id(tenant_id)
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            """
            UPDATE public.sync_outbox
            SET status = 'PENDING', attempts = 0, next_retry_at = CURRENT_TIMESTAMP, last_error = NULL
            WHERE tenant_id = %s AND status IN ('FAILED', 'DEAD_LETTER');
            """,
            (tid,),
        )
        return int(cur.rowcount or 0)


def get_sync_status(tenant_id: str = None) -> dict:
    tid = resolve_sync_tenant_id(tenant_id)
    counts = {s: 0 for s in ('PENDING', 'IN_FLIGHT', 'SYNCED', 'FAILED', 'DEAD_LETTER')}
    node_state = None
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute(
            "SELECT status, COUNT(*) AS c FROM public.sync_outbox WHERE tenant_id = %s GROUP BY status;",
            (tid,),
        )
        for row in cur.fetchall():
            counts[row['status']] = int(row['c'])
        cur.execute(
            "SELECT node_id, node_role, is_online, last_online_at, last_sync_at, last_error, updated_at "
            "FROM public.sync_node_state WHERE tenant_id = %s AND node_id = %s;",
            (tid, get_node_id()),
        )
        ns = cur.fetchone()
        node_state = dict(ns) if ns else None
    return {
        'tenant_id': tid,
        'node_id': get_node_id(),
        'node_role': get_node_role(),
        'db_mode': (os.environ.get('DB_MODE') or 'cloud').strip().lower(),
        'storage_provider': (os.environ.get('STORAGE_PROVIDER') or 'auto').strip().lower(),
        'counts': counts,
        'pending_total': counts['PENDING'] + counts['FAILED'] + counts['IN_FLIGHT'],
        'dead_letter_total': counts['DEAD_LETTER'],
        'node_state': node_state,
    }
