# services/sync/worker.py
# Resilient Local<->Cloud Sync Worker, Backoff Scheduler & Non-Blocking Readiness Probe
# Architectural Standards: Strictly <= 220 lines per file

import logging
import os
import threading
from erp_core.shared.object_storage import push_local_file_to_remote
from services.pg.db_pool import get_db_cursor
from .inbox import pull_cloud_inbox
from .outbox import get_node_role, get_sync_status, resolve_sync_tenant_id, update_node_state
from .transport import default_transport

logger = logging.getLogger("sync_worker")
_WORKER_STOP = threading.Event()
_WORKER_THREAD = None
_WORKER_LOCK = threading.Lock()


def _claim_due_events(tid: str, batch_size: int) -> list:
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            """
            WITH picked AS (
                SELECT id FROM public.sync_outbox
                WHERE tenant_id = %s
                  AND status IN ('PENDING', 'FAILED')
                  AND next_retry_at <= CURRENT_TIMESTAMP
                ORDER BY id ASC
                LIMIT %s
                FOR UPDATE SKIP LOCKED
            )
            UPDATE public.sync_outbox o
            SET status = 'IN_FLIGHT'
            FROM picked
            WHERE o.id = picked.id
            RETURNING o.id, o.event_id, o.node_id, o.entity_type, o.entity_id, o.operation,
                      o.idempotency_key, o.payload_json, o.payload_sha256, o.attempts, o.max_attempts;
            """,
            (tid, max(1, min(int(batch_size or 25), 100))),
        )
        return [dict(r) for r in cur.fetchall()]


def _mark_synced(tid: str, row_ids: list):
    if not row_ids:
        return
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            "UPDATE public.sync_outbox SET status = 'SYNCED', synced_at = CURRENT_TIMESTAMP, last_error = NULL "
            "WHERE tenant_id = %s AND id = ANY(%s);",
            (tid, row_ids),
        )


def _mark_failed(tid: str, rows: list, err_msg: str):
    if not rows:
        return
    short_err = str(err_msg)[:500]
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        for row in rows:
            next_attempts = int(row.get('attempts') or 0) + 1
            max_att = int(row.get('max_attempts') or 8)
            new_status = 'DEAD_LETTER' if next_attempts >= max_att else 'FAILED'
            delay_sec = min(300, 2 ** min(next_attempts, 8))
            cur.execute(
                """
                UPDATE public.sync_outbox
                SET status = %s, attempts = %s,
                    next_retry_at = CURRENT_TIMESTAMP + (%s * INTERVAL '1 second'),
                    last_error = %s
                WHERE tenant_id = %s AND id = %s;
                """,
                (new_status, next_attempts, delay_sec, short_err, tid, row['id']),
            )


def run_sync_cycle(tenant_id: str = None, batch_size: int = 25, transport_fn=None, media_uploader_fn=None) -> dict:
    """Drains due outbox events (media + data) to cloud with backoff; safe when offline."""
    tid = resolve_sync_tenant_id(tenant_id)
    rows = _claim_due_events(tid, batch_size)
    if not rows:
        return {'online': True, 'claimed': 0, 'synced': 0, 'failed': 0, 'skipped_idle': True}
    media_rows = [r for r in rows if r['operation'] == 'MEDIA_UPLOAD']
    data_rows = [r for r in rows if r['operation'] != 'MEDIA_UPLOAD']
    uploader = media_uploader_fn or push_local_file_to_remote
    transport = transport_fn or default_transport
    synced_ids, failed_rows, last_err = [], [], None

    for mr in media_rows:
        try:
            key = (mr.get('payload_json') or {}).get('storage_key') or mr['entity_id']
            uploader(key, tenant_id=tid)
            synced_ids.append(mr['id'])
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            failed_rows.append(mr)

    if data_rows:
        try:
            res = transport(data_rows, tid)
            if int((res or {}).get('rejected', 0)) > 0:
                last_err = f"Cloud rejected {res['rejected']} event(s)"
                failed_rows.extend(data_rows)
            else:
                synced_ids.extend(r['id'] for r in data_rows)
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            failed_rows.extend(data_rows)

    _mark_synced(tid, synced_ids)
    _mark_failed(tid, failed_rows, last_err or 'Sync failed')
    is_online = len(failed_rows) == 0
    update_node_state(is_online=is_online, synced=bool(synced_ids), last_error=last_err, tenant_id=tid)
    return {'online': is_online, 'claimed': len(rows), 'synced': len(synced_ids), 'failed': len(failed_rows), 'last_error': last_err}


def run_full_sync_cycle(
    tenant_id: str = None,
    batch_size: int = 25,
    transport_fn=None,
    media_uploader_fn=None,
    pull_transport_fn=None,
) -> dict:
    """Runs Local->Cloud push followed by Cloud->Local safe inbox pull when online."""
    push_res = run_sync_cycle(
        tenant_id=tenant_id, batch_size=batch_size,
        transport_fn=transport_fn, media_uploader_fn=media_uploader_fn,
    )
    if not push_res.get('online'):
        pull_res = {'online': False, 'pulled': 0, 'duplicates_skipped': 0, 'rejected': 0, 'skipped_offline': True}
    else:
        pull_res = pull_cloud_inbox(
            tenant_id=tenant_id, batch_size=batch_size, pull_transport_fn=pull_transport_fn,
        )
    overall_online = bool(push_res.get('online') and pull_res.get('online', True))
    idle = bool(push_res.get('skipped_idle') and int(pull_res.get('pulled') or 0) == 0)
    return {**push_res, 'online': overall_online, 'pulled': int(pull_res.get('pulled') or 0), 'pull': pull_res, 'skipped_idle': idle}


def sync_readiness_probe() -> dict:
    """Non-blocking Local-First probe: never degrades local readiness when offline."""
    try:
        st = get_sync_status()
        return {'ok': True, 'node_role': st['node_role'], 'pending': st['pending_total'], 'dead_letter': st['dead_letter_total']}
    except Exception as exc:
        logger.debug("Sync probe skipped: %s", exc)
        return {'ok': True, 'node_role': get_node_role(), 'sync_ready': False}


def start_background_sync_worker(interval_seconds: int = None):
    global _WORKER_THREAD
    with _WORKER_LOCK:
        if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
            return _WORKER_THREAD
        _WORKER_STOP.clear()
        interval = max(5, int(interval_seconds or os.environ.get('SYNC_INTERVAL_SECONDS', '30')))

        def _loop():
            while not _WORKER_STOP.is_set():
                try:
                    run_full_sync_cycle()
                except Exception as exc:
                    logger.warning("Background sync cycle deferred: %s", exc)
                _WORKER_STOP.wait(interval)

        _WORKER_THREAD = threading.Thread(target=_loop, name="lp-sync-worker", daemon=True)
        _WORKER_THREAD.start()
        return _WORKER_THREAD


def stop_background_sync_worker():
    _WORKER_STOP.set()