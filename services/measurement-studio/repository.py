# services/measurement-studio/repository.py
# Isolated Persistence Layer for studio.garment_measurements_studio ONLY
# ZERO access to public.customers, public.orders, or public.production_orders.
# Architectural Standards: Strictly <= 220 lines per file

import json
from db import get_studio_cursor
from storage import store_studio_image, apply_dual_read


class SessionLockedError(Exception):
    """Raised when attempting to modify an already approved studio session (409)."""


def _clean(val) -> str:
    return str(val or '').strip()


def _serialize_json(val, default) -> str:
    if val is None:
        return json.dumps(default)
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    if isinstance(val, str):
        try:
            json.loads(val)
            return val
        except Exception:
            return json.dumps(default)
    return json.dumps(default)


def save_studio_session(payload: dict, actor_name: str = '') -> dict:
    data = payload.get('data') if isinstance(payload.get('data'), dict) else payload
    session_id = _clean(data.get('id')) or None
    order_id = _clean(data.get('order_id') or data.get('orderId')) or None
    customer_id = _clean(data.get('customer_id') or data.get('customerId')) or None
    customer_name = _clean(data.get('customer_name') or data.get('customerName'))
    raw_image = data.get('image_url') or data.get('imageUrl') or data.get('image_data') or ''
    storage_res = store_studio_image(raw_image, order_id or session_id or 'session')
    image_url = storage_res['image_url']
    storage_path = storage_res['image_storage_path'] or _clean(data.get('image_storage_path') or data.get('imageStoragePath')) or None
    orientation = _clean(data.get('a4_orientation') or data.get('a4Orientation') or 'portrait')
    unit = _clean(data.get('preferred_unit') or data.get('preferredUnit') or data.get('unit') or 'cm')
    status = _clean(data.get('status') or 'draft')
    notes = _clean(data.get('notes')) or None
    created_by = _clean(actor_name or data.get('created_by') or data.get('createdBy')) or 'studio-user'

    corners_json = _serialize_json(data.get('a4_corners') or data.get('a4Corners'), [])
    homography_json = _serialize_json(data.get('homography_matrix') or data.get('H_imgToWorld') or data.get('homographyMatrix'), [])
    measurements_json = _serialize_json(data.get('measurements_data') or data.get('measurements') or data.get('measurementsData'), [])
    diagnostics_json = _serialize_json(data.get('diagnostics'), {})

    with get_studio_cursor(commit=True) as cur:
        saved_row = None
        if session_id:
            cur.execute(
                "SELECT status FROM studio.garment_measurements_studio "
                "WHERE id = %s::uuid AND is_deleted = FALSE LIMIT 1;",
                (session_id,),
            )
            existing = cur.fetchone()
            existing_status = _clean(existing.get('status')).lower() if existing else ''
            if existing_status == 'approved':
                raise SessionLockedError('لا يمكن تعديل جلسة مقاسات معتمدة  الجلسة مقفلة بعد الاعتماد')
            cur.execute("""
                UPDATE studio.garment_measurements_studio
                SET order_id = %s, customer_id = %s, customer_name = %s,
                    image_url = %s, image_storage_path = %s, a4_orientation = %s,
                    a4_corners = %s::jsonb, homography_matrix = %s::jsonb,
                    measurements_data = %s::jsonb, diagnostics = %s::jsonb,
                    preferred_unit = %s, status = %s, notes = %s, updated_at = NOW()
                WHERE id = %s::uuid AND is_deleted = FALSE
                  AND LOWER(COALESCE(status, '')) <> 'approved'
                RETURNING *;
            """, (
                order_id, customer_id, customer_name,
                image_url, storage_path, orientation,
                corners_json, homography_json,
                measurements_json, diagnostics_json,
                unit, status, notes, session_id,
            ))
            saved_row = cur.fetchone()
            if existing and not saved_row:
                raise SessionLockedError('لا يمكن تعديل جلسة مقاسات معتمدة  الجلسة مقفلة بعد الاعتماد')

        if not saved_row:
            cur.execute("""
                INSERT INTO studio.garment_measurements_studio (
                    id, order_id, customer_id, customer_name,
                    image_url, image_storage_path, a4_orientation,
                    a4_corners, homography_matrix, measurements_data,
                    diagnostics, preferred_unit, status, notes, created_by
                ) VALUES (
                    COALESCE(%s::uuid, gen_random_uuid()), %s, %s, %s,
                    %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb,
                    %s, %s, %s, %s
                )
                RETURNING *;
            """, (
                session_id, order_id, customer_id, customer_name,
                image_url, storage_path, orientation,
                corners_json, homography_json, measurements_json, diagnostics_json,
                unit, status, notes, created_by,
            ))
            saved_row = cur.fetchone()

        return apply_dual_read(dict(saved_row)) if saved_row else {}


def get_session_by_order(identifier: str) -> dict:
    ident = _clean(identifier)
    if not ident:
        return {}
    with get_studio_cursor(commit=False) as cur:
        cur.execute("""
            SELECT * FROM studio.garment_measurements_studio
            WHERE is_deleted = FALSE AND (order_id = %s OR id::text = %s)
            ORDER BY created_at DESC
            LIMIT 1;
        """, (ident, ident))
        row = cur.fetchone()
        return apply_dual_read(dict(row)) if row else {}


def get_recent_sessions(limit: int = 20) -> list:
    safe_limit = max(1, min(int(limit or 20), 100))
    with get_studio_cursor(commit=False) as cur:
        cur.execute("""
            SELECT id, order_id, customer_id, customer_name, image_url, image_storage_path,
                   a4_orientation, preferred_unit, status, notes, created_by,
                   created_at, updated_at, diagnostics,
                   jsonb_array_length(
                       CASE WHEN jsonb_typeof(measurements_data) = 'array'
                            THEN measurements_data ELSE '[]'::jsonb END
                   ) AS lines_count
            FROM studio.garment_measurements_studio
            WHERE is_deleted = FALSE
            ORDER BY created_at DESC
            LIMIT %s;
        """, (safe_limit,))
        return [apply_dual_read(dict(r)) for r in (cur.fetchall() or [])]


def mark_session_approved(target: str, next_status: str = 'approved') -> dict:
    clean_target = _clean(target)
    if not clean_target:
        raise ValueError('معرف الجلسة أو رقم الطلب مطلوب للاعتماد')
    with get_studio_cursor(commit=True) as cur:
        cur.execute("""
            UPDATE studio.garment_measurements_studio
            SET status = %s, updated_at = NOW()
            WHERE is_deleted = FALSE AND (id::text = %s OR order_id = %s)
            RETURNING *;
        """, (_clean(next_status) or 'approved', clean_target, clean_target))
        row = cur.fetchone()
        if not row:
            raise ValueError(f'لم يتم العثور على جلسة مقاسات بالمعرف {clean_target}')
        return apply_dual_read(dict(row))
