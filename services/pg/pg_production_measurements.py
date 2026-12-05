# services/pg/pg_production_measurements.py
# Atomic Production Order Measurements Sync Repository (from measurement-studio)

import json
from .db_pool import get_db_cursor
from .pg_audit import log_audit_event


def sync_production_measurements_pg(
    order_id,
    session_id,
    measurements_data,
    *,
    actor_id,
    correlation_id,
    idem_key,
    source_service=None,
):
    """Persists approved measurement-studio specs into public.production_orders and logs audit."""
    spec_json = json.dumps(measurements_data, ensure_ascii=False)
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            """
            UPDATE public.production_orders
            SET measurements_spec = %s::jsonb, updated_at = CURRENT_TIMESTAMP
            WHERE order_id = %s OR production_order_no = %s OR id::text = %s
            RETURNING id, order_id, production_order_no, measurements_spec, updated_at;
            """,
            (spec_json, order_id, f"PO-{order_id}", order_id),
        )
        updated_rows = [dict(r) for r in (cur.fetchall() or [])]
        log_audit_event(
            'PRODUCTION_ORDER_MEASUREMENTS',
            order_id or session_id,
            'MEASUREMENTS_SYNC',
            user_id=actor_id,
            new_values={
                'session_id': session_id,
                'updated_count': len(updated_rows),
                'correlation_id': correlation_id,
                'idempotency_key': idem_key,
                'source_service': source_service,
            },
            details=f"مزامنة مقاسات معتمدة من measurement-studio للطلب {order_id}",
            cur=cur,
        )
    return updated_rows
