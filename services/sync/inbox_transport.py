# services/sync/inbox_transport.py
# Cloud-to-Local Inbox Ref Validators & Remote Pull Transports (HTTP / Cloud PG)
# Architectural Standards: Strictly <= 220 lines per file

import json
import os
import re
import urllib.parse
import urllib.request
import uuid
import psycopg2
from psycopg2 import extras

CLOUD_REF_RE = re.compile(r'^CLD-[A-Za-z0-9_-]{4,60}$')
UUID_REF_RE = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
)
TYPE_PREFIXES = {
    'draft_order': 'ORD',
    'studio_measurement': 'STD',
    'customer_lead': 'CUS',
}


def is_valid_cloud_ref_id(ref_id: str) -> bool:
    val = str(ref_id or '').strip()
    return bool(CLOUD_REF_RE.match(val) or UUID_REF_RE.match(val))


def generate_cloud_ref_id(record_type: str) -> str:
    prefix = TYPE_PREFIXES.get(str(record_type or '').strip(), 'REC')
    return f"CLD-{prefix}-{uuid.uuid4().hex[:12].upper()}"


def fetch_remote_inbox_via_http(tenant_id: str, limit: int = 25) -> list:
    base_url = (os.environ.get('CLOUD_INBOX_URL') or '').strip()
    if not base_url or not base_url.lower().startswith(('http://', 'https://')):
        raise ConnectionError("CLOUD_INBOX_URL not configured or invalid scheme")
    sep = '&' if '?' in base_url else '?'
    qs = urllib.parse.urlencode({'status': 'PENDING_PULL', 'limit': max(1, min(int(limit or 25), 100))})
    url = f"{base_url}{sep}{qs}"
    headers = {'Accept': 'application/json', 'X-Tenant-ID': tenant_id}
    token = (os.environ.get('CLOUD_SYNC_TOKEN') or '').strip()
    if token:
        headers['Authorization'] = f"Bearer {token}"
    req = urllib.request.Request(url, method='GET', headers=headers)
    with urllib.request.urlopen(req, timeout=int(os.environ.get('SYNC_HTTP_TIMEOUT', '15'))) as resp:  # nosec B310
        if resp.status != 200:
            raise ConnectionError(f"Cloud inbox HTTP error: {resp.status}")
        body = json.loads(resp.read().decode('utf-8'))
    if isinstance(body, list):
        return body
    return list(body.get('items') or body.get('data') or [])


def fetch_remote_inbox_via_cloud_pg(tenant_id: str, limit: int = 25) -> list:
    cloud_dsn = (os.environ.get('DATABASE_URL') or '').strip()
    local_dsn = (os.environ.get('LOCAL_DATABASE_URL') or '').strip()
    if not cloud_dsn or cloud_dsn == local_dsn:
        raise ConnectionError("Distinct cloud DATABASE_URL not configured")
    lim = max(1, min(int(limit or 25), 100))
    conn = psycopg2.connect(cloud_dsn, connect_timeout=10)
    try:
        with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
            from services.security.tenant_context import apply_tenant_rls
            apply_tenant_rls(cur, tenant_id=tenant_id, system_bypass=False)
            cur.execute(
                """
                SELECT cloud_ref_id, source_node_id, record_type, idempotency_key,
                       payload_json, payload_sha256, created_at
                FROM public.sync_cloud_inbox
                WHERE tenant_id = %s AND status = 'PENDING_PULL'
                ORDER BY id ASC
                LIMIT %s;
                """,
                (tenant_id, lim),
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def default_pull_transport(tenant_id: str, limit: int = 25):
    """Returns remote inbox items if remote cloud transport is configured, else None for local staging."""
    if (os.environ.get('CLOUD_INBOX_URL') or '').strip():
        return fetch_remote_inbox_via_http(tenant_id, limit=limit)
    cloud_dsn = (os.environ.get('DATABASE_URL') or '').strip()
    local_dsn = (os.environ.get('LOCAL_DATABASE_URL') or '').strip()
    if cloud_dsn and local_dsn and cloud_dsn != local_dsn:
        return fetch_remote_inbox_via_cloud_pg(tenant_id, limit=limit)
    return None