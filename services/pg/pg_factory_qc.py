import datetime
import logging
from .db_pool import get_db_cursor, clean_num, clean_str, generate_id
from .pg_audit import get_active_user_context, resolve_active_user_id
from .stage_normalizer import resolve_stage_due_date, normalize_canonical_stage

logger = logging.getLogger("LittlePrincesses_PG_FactoryQC")


def resolve_inspector_name(data, prefer_approved_by=False):
    """استخراج اسم المفتش/المستخدم المسجّل فعلياً من سياق الجلسة أو الطلب دون قيم وهمية"""
    ctx_user = None
    try:
        from flask import g, session, request, has_request_context
        if has_request_context():
            cu = getattr(g, 'current_user', None) or getattr(request, 'active_user', None) or getattr(g, 'user', None) or getattr(g, 'user_id', None)
            if isinstance(cu, dict):
                ctx_user = cu.get('full_name') or cu.get('username') or cu.get('id')
            elif cu:
                ctx_user = str(cu)
            if not ctx_user and session:
                ctx_user = session.get('full_name') or session.get('username') or session.get('user_id') or session.get('user')
    except Exception:
        pass
    req_name = (data.get('approved_by') or data.get('inspector_name')) if prefer_approved_by else (data.get('inspector_name') or data.get('approved_by'))
    return clean_str(ctx_user or req_name or get_active_user_context() or 'admin') or 'admin'


def submit_tailor_stage_completion(payload):
    data = payload.get('data') or payload
    po_id = clean_str(data.get('order_id') or data.get('id') or data.get('production_order_no'))
    tailor_notes = clean_str(data.get('notes') or data.get('tailor_notes') or '')

    with get_db_cursor(commit=True) as cur:
        cur.execute("""
            SELECT * FROM production_orders 
            WHERE id = %s OR production_order_no = %s OR order_id = %s OR production_order_no = 'PO-' || %s OR id = 'PRD-' || %s
            LIMIT 1 FOR UPDATE;
        """, (po_id, po_id, po_id, po_id, po_id))
        po = cur.fetchone()
        if not po:
            raise ValueError(f"لم يتم العثور على أمر التشغيل: {po_id}")

        cur_stage = po.get('stage') or 'القص والتحضير ✂️'
        target_deadline = resolve_stage_due_date(po, cur_stage)

        today_dt = datetime.date.today()
        is_on_time = True
        if target_deadline:
            try:
                deadline_dt = target_deadline if isinstance(target_deadline, datetime.date) else datetime.datetime.strptime(str(target_deadline)[:10], "%Y-%m-%d").date()
                is_on_time = (today_dt <= deadline_dt)
            except Exception:
                is_on_time = True

        full_notes = po.get('notes') or ''
        if tailor_notes:
            stamp = f"[إنجاز الخياط {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}: {tailor_notes}]"
            full_notes = f"{full_notes} | {stamp}".strip(" |")

        cur.execute("""
            UPDATE production_orders
            SET tailor_status = 'ready_for_inspection',
                tailor_completed_at = CURRENT_TIMESTAMP,
                is_on_time = %s, notes = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s RETURNING *;
        """, (is_on_time, full_notes, po['id']))
        res = dict(cur.fetchone())

        for fld in ['start_date', 'due_date', 'cutting_due_date', 'sewing_due_date',
                    'embroidery_due_date', 'finishing_due_date', 'tailor_completed_at',
                    'created_at', 'updated_at']:
            if res.get(fld):
                res[fld] = str(res[fld])
        res['is_on_time'] = is_on_time
        res['success'] = True
        res['message'] = "تم رفع إشعار إتمام العمل للمشرف وتوثيق الالتزام بالموعد بنجاح 👏"
        return res


def reject_tailor_job_and_rework(payload):
    data = payload.get('data') or payload
    po_id = clean_str(data.get('order_id') or data.get('id') or data.get('production_order_id'))
    defect_type = clean_str(data.get('defect_type') or 'مقاسات غير مطابقة')
    defect_category = clean_str(data.get('defect_category') or 'معمل وتفصيل')
    severity = clean_str(data.get('severity') or 'Medium')
    root_cause = clean_str(data.get('root_cause') or 'عدم مطابقة مقاسات الأميرة أو عيب في خياطة الفستان')
    corrective_action = clean_str(data.get('corrective_action') or 'إعادة ضبط المقاسات والسحاب ومعالجة العيب المطلوب')
    inspector_name = resolve_inspector_name(data, prefer_approved_by=False)
    rework_cost = clean_num(data.get('rework_cost') or 0.0)
    rework_hours = clean_num(data.get('rework_hours') or 0.0)
    defect_notes = clean_str(data.get('defect_note') or data.get('notes') or data.get('quality_notes') or '')
    if rework_hours > 0:
        defect_notes = f"{defect_notes} [ساعات التعديل: {rework_hours}h]".strip()

    with get_db_cursor(commit=True) as cur:
        cur.execute("""
            SELECT po.*, COALESCE(p.model_name, po.product_name, 'موديل راقي') as product_model_name
            FROM production_orders po
            LEFT JOIN orders o ON po.order_id = o.id
            LEFT JOIN products p ON COALESCE(po.product_id, o.product_id) = p.id
            WHERE po.id = %s OR po.production_order_no = %s OR po.order_id = %s
               OR po.production_order_no = 'PO-' || %s OR po.id = 'PRD-' || %s
               OR o.order_no = %s OR o.id = %s
            LIMIT 1 FOR UPDATE OF po;
        """, (po_id, po_id, po_id, po_id, po_id, clean_str(data.get('order_no') or po_id), po_id))
        po = cur.fetchone()
        if not po:
            raise ValueError(f"لم يتم العثور على أمر التشغيل: {po_id}")

        cur_stage = po.get('stage') or 'الفحص والتشطيب النهائي 🔍'
        pieces_count = int(po.get('pieces_count') or 1)
        today_date = datetime.date.today()

        prod_id = po.get('product_id')
        if prod_id:
            cur.execute("SELECT id FROM products WHERE id = %s LIMIT 1;", (prod_id,))
            if not cur.fetchone():
                prod_id = None

        cur.execute("SELECT id FROM users WHERE username = %s OR full_name = %s LIMIT 1;", (inspector_name, inspector_name))
        u_row = cur.fetchone()
        insp_uid = u_row['id'] if u_row else resolve_active_user_id(cur, get_active_user_context() or inspector_name)
        po_clr = po.get('dress_color') or po.get('selected_color') or po.get('color') or ''
        po_sz = po.get('size_code') or ''
        po_sku = po.get('production_order_no') or po['id']
        po_model = po.get('model_id') or prod_id or ''

        insp_id = generate_id("INSP")
        cur.execute("""
            INSERT INTO quality_inspections (
                id, inspection_date, product_id, product_name, sku, model_id,
                color, size, production_order_id, production_stage, quantity_checked,
                quantity_passed, quantity_failed, inspection_result, inspector_id, inspector_name,
                notes, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                0, %s, 'FAIL', %s, %s,
                %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            ) RETURNING id;
        """, (
            insp_id, today_date, prod_id, po.get('product_model_name'), po_sku, po_model,
            po_clr, po_sz, po['id'], cur_stage, pieces_count,
            pieces_count, insp_uid, inspector_name, f"تم الرفض للتعديل: {defect_type} - {defect_notes}"
        ))

        def_id = generate_id("DEF")
        cur.execute("""
            INSERT INTO quality_defects (
                id, defect_date, inspection_id, product_id, product_name,
                sku, model_id, color, size, production_order_id, production_stage,
                defect_type, defect_category, severity, affected_quantity,
                root_cause, corrective_action, rework_cost, notes, status, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s, 'Open', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            ) RETURNING *;
        """, (
            def_id, today_date, insp_id, prod_id, po.get('product_model_name'),
            po_sku, po_model, po_clr, po_sz, po['id'], cur_stage,
            defect_type, defect_category, severity, pieces_count,
            root_cause, corrective_action, rework_cost, defect_notes
        ))

        cur.execute("""
            UPDATE production_orders
            SET tailor_status = 'rework', status = 'In Progress', wage_credited = false, quality_score = 2.0,
                quality_notes = %s, notes = COALESCE(notes, '') || ' | ' || %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s RETURNING *;
        """, (
            f"مرفوض من الجودة ({defect_type}): {defect_notes}",
            f"⚠️ مطلوب تعديل للخياط ({defect_type})",
            po['id']
        ))
        res = dict(cur.fetchone())

        for fld in ['start_date', 'due_date', 'cutting_due_date', 'sewing_due_date',
                    'embroidery_due_date', 'finishing_due_date', 'tailor_completed_at',
                    'created_at', 'updated_at']:
            if res.get(fld):
                res[fld] = str(res[fld])
        clean_stg = cur_stage.replace('', '').replace('', '').replace('', '').replace('', '').strip()
        cur.execute(
            "UPDATE order_stages SET qa_status = 'Failed', qa_score = 2.0, qa_notes = %s, status = 'Rework', qa_inspected_at = CURRENT_TIMESTAMP "
            "WHERE (production_order_id = %s OR order_id = %s) AND (stage_name ILIKE %s OR stage_name ILIKE %s);",
            (f'{defect_type}: {defect_notes}', po['id'], po.get('order_id'), f'%{clean_stg}%', f'%{cur_stage}%'),
        )
        if po.get('order_id'):
            stg_key = normalize_canonical_stage(cur_stage) or 'sewing'
            ord_st = {'cutting': 'Cutting', 'sewing': 'Sewing', 'embroidery': 'Embroidery', 'finishing': 'Inspection'}.get(stg_key, 'Sewing')
            cur.execute("UPDATE orders SET production_status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s OR order_no = %s;", (ord_st, po['order_id'], po['order_id']))
        res['defect_id'] = def_id
        res['inspection_id'] = insp_id
        res['success'] = True
        res['message'] = f"تم توثيق العيب ({defect_type}) في سوبابيز وإرجاع الفستان للخياط للتعديل بنجاح ⚠️"
        return res
