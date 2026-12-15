# services/sync/transport.py
# Cloud Sync Ingest (Idempotent SHA-256 Ledger) & HTTP / Cloud-PG Transports
# Architectural Standards: Strictly <= 220 lines per file

import json
import os
import urllib.request
import psycopg2
from psycopg2 import extras
from services.pg.db_pool import get_db_cursor
from .outbox import compute_payload_sha256, get_node_id, resolve_sync_tenant_id


def ingest_sync_batch_on_cursor(cur, events: list, tenant_id: str) -> dict:
    """Applies incoming sync events idempotently with SHA-256 verification."""
    applied, duplicates, rejected, results = 0, 0, 0, []
    for ev in (events or []):
        if not isinstance(ev, dict):
            rejected += 1
            results.append({'status': 'rejected', 'reason': 'invalid_event_object'})
            continue
        idem = str(ev.get('idempotency_key') or '').strip()[:128]
        ev_id = str(ev.get('event_id') or '').strip()[:64]
        src = str(ev.get('node_id') or ev.get('source_node_id') or 'UNKNOWN').strip()[:64]
        etype = str(ev.get('entity_type') or '').strip()[:64]
        eid = str(ev.get('entity_id') or '').strip()[:128]
        payload = ev.get('payload_json') if isinstance(ev.get('payload_json'), dict) else {}
        expected_sha = str(ev.get('payload_sha256') or '').strip().lower()
        actual_sha = compute_payload_sha256(payload)
        if not idem or not ev_id or not etype or not eid or expected_sha != actual_sha:
            rejected += 1
            results.append({
                'event_id': ev_id, 'idempotency_key': idem,
                'status': 'rejected', 'reason': 'checksum_or_field_mismatch',
            })
            continue
        cur.execute(
            """
            INSERT INTO public.sync_applied_events
                (tenant_id, idempotency_key, event_id, source_node_id, entity_type, entity_id, payload_sha256)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
            RETURNING idempotency_key;
            """,
            (tenant_id, idem, ev_id, src, etype, eid, actual_sha),
        )
        if cur.fetchone():
            applied += 1
            results.append({'event_id': ev_id, 'idempotency_key': idem, 'status': 'applied'})
        else:
            duplicates += 1
            results.append({'event_id': ev_id, 'idempotency_key': idem, 'status': 'duplicate_skipped'})
    return {'applied': applied, 'duplicates_skipped': duplicates, 'rejected': rejected, 'results': results}


def ingest_sync_batch(events: list, tenant_id: str = None) -> dict:
    tid = resolve_sync_tenant_id(tenant_id)
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        return ingest_sync_batch_on_cursor(cur, events, tid)


def send_via_http(events: list, tenant_id: str) -> dict:
    url = (os.environ.get('CLOUD_SYNC_URL') or '').strip()
    if not url or not url.lower().startswith(('http://', 'https://')):
        raise ConnectionError("CLOUD_SYNC_URL not configured or invalid scheme")
    headers = {'Content-Type': 'application/json', 'X-Tenant-ID': tenant_id}
    token = (os.environ.get('CLOUD_SYNC_TOKEN') or '').strip()
    if token:
        headers['Authorization'] = f"Bearer {token}"
    data = json.dumps(
        {'events': events, 'source_node_id': get_node_id()},
        ensure_ascii=False, default=str,
    ).encode('utf-8')
    req = urllib.request.Request(url, data=data, method='POST', headers=headers)
    with urllib.request.urlopen(req, timeout=int(os.environ.get('SYNC_HTTP_TIMEOUT', '15'))) as resp:  # nosec B310
        if resp.status not in (200, 201):
            raise ConnectionError(f"Cloud sync HTTP error: {resp.status}")
        return json.loads(resp.read().decode('utf-8'))


def send_via_cloud_pg(events: list, tenant_id: str) -> dict:
    cloud_dsn = (os.environ.get('DATABASE_URL') or '').strip()
    local_dsn = (os.environ.get('LOCAL_DATABASE_URL') or '').strip()
    if not cloud_dsn or cloud_dsn == local_dsn:
        raise ConnectionError("Distinct cloud DATABASE_URL not configured")
    conn = psycopg2.connect(cloud_dsn, connect_timeout=10)
    try:
        with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
            from services.security.tenant_context import apply_tenant_rls
            apply_tenant_rls(cur, tenant_id=tenant_id, system_bypass=False)
            res = ingest_sync_batch_on_cursor(cur, events, tenant_id)
        conn.commit()
        return res
    finally:
        conn.close()


def default_transport(events: list, tenant_id: str) -> dict:
    if (os.environ.get('CLOUD_SYNC_URL') or '').strip():
        return send_via_http(events, tenant_id)
    return send_via_cloud_pg(events, tenant_id)
