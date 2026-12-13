# services/sync/inbox_review.py
# Single-Point Local Review, Materialized Approval & Rejection of Cloud Drafts
# Architectural Standards: Strictly <= 220 lines per file

import uuid
from services.pg.db_pool import get_db_cursor
from .inbox_materialize import materialize_inbox_record
from .outbox import resolve_sync_tenant_id

LOCAL_ENTITY_MAP = {
    'draft_order': ('order', 'ORD'),
    'studio_measurement': ('measurement_session', 'STD'),
    'customer_lead': ('customer', 'CUS'),
}


class InboxConflictError(ValueError):
    """Raised when attempting to approve or reject an already finalized inbox record."""


def _finalize_inbox_item(
    inbox_id: int,
    target_status: str,
    reviewed_by: str,
    local_entity_id: str = None,
    review_note: str = None,
    tenant_id: str = None,
    approver_fn=None,
    materialize: bool = True,
) -> dict:
    tid = resolve_sync_tenant_id(tenant_id)
    reviewer = (str(reviewed_by or 'admin').strip() or 'admin')[:64]
    note = str(review_note)[:500] if review_note else None
    with get_db_cursor(commit=True, tenant_id=tid) as cur:
        cur.execute(
            "SELECT * FROM public.sync_cloud_inbox WHERE tenant_id = %s AND id = %s FOR UPDATE;",
            (tid, int(inbox_id)),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError("Cloud inbox record not found")
        item = dict(row)
        if item['status'] not in ('PENDING_PULL', 'PULLED'):
            raise InboxConflictError(f"Inbox record already finalized with status {item['status']}")
        loc_type, loc_id = None, None
        if target_status == 'APPROVED':
            default_type, prefix = LOCAL_ENTITY_MAP[item['record_type']]
            explicit_id = str(local_entity_id or '').strip()
            if approver_fn is not None:
                loc_type, loc_id = approver_fn(cur, item, tid)
            elif explicit_id:
                loc_type, loc_id = default_type, explicit_id[:128]
            elif materialize:
                loc_type, loc_id = materialize_inbox_record(cur, item, tid, reviewed_by=reviewer)
            else:
                loc_type = default_type
                loc_id = f"LOC-{prefix}-{uuid.uuid4().hex[:10].upper()}"[:128]
        cur.execute(
            """
            UPDATE public.sync_cloud_inbox
            SET status = %s,
                pulled_at = COALESCE(pulled_at, CURRENT_TIMESTAMP),
                local_entity_type = COALESCE(%s, local_entity_type),
                local_entity_id = COALESCE(%s, local_entity_id),
                reviewed_by = %s,
                review_note = %s,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE tenant_id = %s AND id = %s
            RETURNING id, cloud_ref_id, record_type, status, local_entity_type,
                      local_entity_id, reviewed_by, review_note, pulled_at, reviewed_at;
            """,
            (target_status, loc_type, loc_id, reviewer, note, tid, int(inbox_id)),
        )
        return dict(cur.fetchone())


def approve_cloud_inbox_item(
    inbox_id: int,
    reviewed_by: str = 'admin',
    local_entity_id: str = None,
    review_note: str = None,
    tenant_id: str = None,
    approver_fn=None,
    materialize: bool = True,
) -> dict:
    return _finalize_inbox_item(
        inbox_id, 'APPROVED', reviewed_by, local_entity_id, review_note, tenant_id, approver_fn, materialize
    )


def reject_cloud_inbox_item(
    inbox_id: int,
    reviewed_by: str = 'admin',
    review_note: str = None,
    tenant_id: str = None,
) -> dict:
    return _finalize_inbox_item(inbox_id, 'REJECTED', reviewed_by, None, review_note, tenant_id, None, False)