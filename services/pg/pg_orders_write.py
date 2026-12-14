# services/pg/pg_orders_write.py
# Order creation, items attachment, POS atomic routing, and atomic sequence numbering
# Architectural Standards: Strictly < 220 lines per file

import json
from .db_pool import get_db_cursor, clean_str, clean_num, generate_id, today_str
from .domain_predicates import is_custom_bespoke_mode
from .pg_receipt_sync import sync_advance_receipt
from .pg_order_stages import create_order_stages
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, get_active_user_context
from .account_resolver import resolve_receiving_account, resolve_account_id, resolve_exchange_rate
from .pg_pos import is_pos_payload, process_pos_sale_atomic
from .pg_tailoring_engine import (
    resolve_tailoring_axes, build_standard_size_spec,
    determine_initial_po_state, attach_cmt_custody_atomic, is_catalog_mto_product
)
from .pg_marketing_bridge import notify_marketing_attribution_async
from .pg_credit_guard import assert_order_credit_limit
from services.security import assert_period_open

def add_order(payload):
    data = payload.get('data') or payload
    raw_uid = clean_str(data.get('created_by') or data.get('user_id') or '')
    resolved_user = raw_uid or get_active_user_context('admin')
    order_id, order_no = clean_str(data.get('id') or data.get('order_id')), clean_str(data.get('order_no'))
    cust_id, c_name = clean_str(data.get('customer_id')), clean_str(data.get('customer_name'))
    camp_id = clean_str(data.get('campaign_id')) or None
    res = None

    with get_db_cursor(commit=True) as cur:
        order_date = clean_str(data.get('order_date') or data.get('date')) or today_str()
        assert_period_open(cur, order_date)

        # Immediate POS Sale Branch (Shields 1 & 4) — blocked for CATALOG_MTO / CUSTOM_BESPOKE
        req_pid = clean_str(data.get('product_id') or data.get('model_id')) or None
        req_mode = clean_str(data.get('item_mode')).upper()
        if is_pos_payload(data) and req_mode not in ('CATALOG_MTO', 'CUSTOM_BESPOKE') and not is_catalog_mto_product(cur, req_pid):
            res = process_pos_sale_atomic(cur, data, resolved_user)
        else:
            if not cust_id or cust_id == 'CUST-GENERAL':
                if c_name:
                    cur.execute("SELECT id FROM customers WHERE name = %s LIMIT 1;", (c_name,))
                    c_row = cur.fetchone()
                    cust_id = c_row['id'] if c_row else None
                if not cust_id or cust_id == 'CUST-GENERAL':
                    cur.execute("INSERT INTO customers (id, name, phone, category, status, notes) VALUES ('CUST-GENERAL', 'عميل عامة (POS)', '967000000000', 'عام', 'Active', 'عميل افتراضي للمبيعات المباشرة') ON CONFLICT (id) DO NOTHING;")
                    cust_id = 'CUST-GENERAL'

            del_date = clean_str(data.get('delivery_date')) or None
            curr = clean_str(data.get('currency') or 'YER'); rate = resolve_exchange_rate(cur, curr, clean_num(data.get('exchange_rate') or 1.0))
            tot_amt, paid_amt = clean_num(data.get('total_amount') or data.get('total') or 0.0), clean_num(data.get('paid_amount') or data.get('paid') or 0.0)
            base_amt = clean_num(data.get('base_amount') or (tot_amt * rate))
            subtotal, discount, tax = clean_num(data.get('subtotal') or tot_amt), clean_num(data.get('discount') or 0.0), clean_num(data.get('tax') or 0.0)
            delivery_fee = clean_num(data.get('delivery_fee') or data.get('delivery') or 0.0)
            if any(v < 0 for v in (tot_amt, paid_amt, subtotal, discount, tax, delivery_fee)) or discount > max(subtotal, tot_amt):
                raise ValueError("قيم الطلب المالية غير صالحة (لا يُسمح بقيم سالبة أو خصم يتجاوز الإجمالي)")
            pay_status = 'Paid' if paid_amt >= tot_amt and tot_amt > 0 else ('Partial' if paid_amt > 0 else 'Unpaid')
            prod_status = clean_str(data.get('production_status') or data.get('status') or 'Pending')
            pay_method, del_mode = clean_str(data.get('payment_method') or 'نقد (كاش)'), clean_str(data.get('delivery_payment_mode') or 'DIRECT_TO_COURIER')
            notes, color_val = clean_str(data.get('notes') or ''), clean_str(data.get('dress_color') or data.get('selected_color') or data.get('color') or '')
            raw_img = clean_str(data.get('model_image') or data.get('image_url') or '')
            from erp_core.shared.object_storage import upload_base64_image, is_base64_image
            if is_base64_image(raw_img):
                stored_img = upload_base64_image(raw_img, 'orders', order_id or order_no or 'ord')['url']
                model_img, img_url = stored_img, stored_img
            else:
                is_b64 = raw_img.startswith('data:image') or len(raw_img) > 500
                model_img, img_url = (raw_img if raw_img else None), (None if is_b64 else (raw_img if raw_img else None))

            ch_id, ch_name = clean_str(data.get('child_id')) or None, clean_str(data.get('child_name'))
            prod_id, p_name = clean_str(data.get('product_id') or data.get('model_id')) or None, clean_str(data.get('product_name') or data.get('model_name') or data.get('name'))
            raw_ord_fb = data.get('fabrics_data') or data.get('fabrics_breakdown') or []
            ord_fb_json = json.dumps(raw_ord_fb, ensure_ascii=False) if raw_ord_fb else '[]'

            existing_o = None
            if order_id or (order_no and not order_no.startswith('POS-') and not order_no.startswith('ORD-NEW')):
                cur.execute("SELECT id, order_no, total_amount, paid_amount, exchange_rate FROM orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;", (order_id or '', order_no or ''))
                existing_o = cur.fetchone()
            if existing_o:
                order_id, order_no = existing_o['id'], existing_o.get('order_no') or order_no
            else:
                order_no = get_next_sequence_number(cur, 'ORD', fallback_prefix='ORD-')
                order_id = order_no

            if not ch_id and cust_id and cust_id != 'CUST-GENERAL':
                if ch_name:
                    cur.execute("SELECT id, child_name FROM children WHERE customer_id = %s AND child_name = %s LIMIT 1;", (cust_id, ch_name))
                    c_ch = cur.fetchone()
                    if c_ch: ch_id = c_ch['id']
                if not ch_id:
                    cur.execute("SELECT id, child_name FROM children WHERE customer_id = %s ORDER BY created_at ASC LIMIT 1;", (cust_id,))
                    c_ch = cur.fetchone()
                    if c_ch:
                        ch_id = c_ch['id']
                        if not ch_name: ch_name = c_ch['child_name']

            assert_order_credit_limit(cur, cust_id, tot_amt, paid_amt, rate, existing_o)
            due_date_val = clean_str(data.get('due_date')) or None
            query = """
                INSERT INTO orders (
                    id, order_no, customer_id, child_id, product_id, model_id,
                    selected_color, color, dress_color, model_image, image_url, order_date, delivery_date, due_date,
                    currency, exchange_rate, subtotal, discount, tax, total_amount,
                    paid_amount, base_amount, payment_status, production_status,
                    payment_method, delivery_fee, delivery_payment_mode, fabrics_data, campaign_id, status, notes, created_by, updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::date, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, 'Active', %s, %s, CURRENT_TIMESTAMP
                )
                ON CONFLICT (id) DO UPDATE SET
                    order_no = COALESCE(orders.order_no, EXCLUDED.order_no), child_id = COALESCE(EXCLUDED.child_id, orders.child_id),
                    dress_color = COALESCE(EXCLUDED.dress_color, orders.dress_color), selected_color = COALESCE(EXCLUDED.selected_color, orders.selected_color), color = COALESCE(EXCLUDED.color, orders.color),
                    total_amount = EXCLUDED.total_amount, paid_amount = EXCLUDED.paid_amount, payment_status = EXCLUDED.payment_status,
                    production_status = EXCLUDED.production_status, delivery_fee = EXCLUDED.delivery_fee, fabrics_data = COALESCE(NULLIF(EXCLUDED.fabrics_data, '[]'::jsonb), orders.fabrics_data),
                    campaign_id = COALESCE(EXCLUDED.campaign_id, orders.campaign_id), notes = EXCLUDED.notes, created_by = COALESCE(orders.created_by, EXCLUDED.created_by), updated_at = CURRENT_TIMESTAMP
                RETURNING *;
            """
            cur.execute(query, (order_id, order_no, cust_id, ch_id, prod_id, prod_id, color_val, color_val, color_val, model_img, img_url, order_date, del_date, due_date_val, curr, rate, subtotal, discount, tax, tot_amt, paid_amt, base_amt, pay_status, prod_status, pay_method, delivery_fee, del_mode, ord_fb_json, camp_id, notes, resolved_user))
            res = dict(cur.fetchone())

            axes = resolve_tailoring_axes(cur, data, prod_id=prod_id)
            if not p_name and axes['custom_design_title']: p_name = axes['custom_design_title']
            items = data.get('items') or []
            if not items and (prod_id or axes['item_mode'] == 'CUSTOM_BESPOKE' or axes['custom_design_title']):
                items = [{'product_id': prod_id, 'product_name': p_name, 'quantity': clean_num(data.get('qty') or 1.0), 'unit_price': tot_amt, 'total_price': tot_amt, 'selected_color': color_val, 'measurement_id': data.get('measurement_id'), 'fabrics_data': raw_ord_fb}]

            first_itm_id = None
            for itm in items:
                itm_id = itm.get('id') or itm.get('order_item_id') or generate_id("OITM")
                if not first_itm_id: first_itm_id = itm_id
                p_id = clean_str(itm.get('product_id')) or prod_id
                i_ax = resolve_tailoring_axes(cur, data, itm=itm, prod_id=p_id)
                i_name = clean_str(itm.get('product_name') or p_name or i_ax['custom_design_title'])
                if p_id or is_custom_bespoke_mode(i_ax) or i_name:
                    qty, u_price = clean_num(itm.get('quantity') or 1.0), clean_num(itm.get('unit_price') or itm.get('price') or (tot_amt / max(1.0, clean_num(itm.get('quantity') or 1.0))))
                    t_price = clean_num(itm.get('total_price') or (qty * u_price))
                    cur.execute("""
                        INSERT INTO order_items (id, order_id, product_id, measurement_id, model_id, product_name, selected_color, color, model_image, image_url, quantity, unit_price, total_price, total_amount, paid_amount, remaining_amount, fabrics_data, notes, item_mode, material_source, sizing_mode, size_matrix_id, size_adjustments_json, custom_design_title, standard_size_disclaimer)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET total_price = EXCLUDED.total_price, total_amount = EXCLUDED.total_amount, paid_amount = EXCLUDED.paid_amount, remaining_amount = EXCLUDED.remaining_amount;
                    """, (itm_id, order_id, p_id, (clean_str(itm.get('measurement_id') or data.get('measurement_id')) or None), p_id, i_name, color_val, color_val, model_img, img_url, qty, u_price, t_price, t_price, paid_amt, max(0.0, t_price - paid_amt), json.dumps(itm.get('fabrics_data') or raw_ord_fb, ensure_ascii=False), clean_str(itm.get('notes') or ''), i_ax['item_mode'], i_ax['material_source'], i_ax['sizing_mode'], i_ax['size_matrix_id'], i_ax['size_adjustments_json'], i_ax['custom_design_title'], i_ax['standard_size_disclaimer']))
                    create_order_stages(cur, order_id, itm_id, p_id, i_name, f"PO-{order_no}")

            raw_acc = clean_str(data.get('account_id') or '')
            cash_acc = resolve_account_id(cur, raw_acc, currency=curr) if raw_acc else resolve_receiving_account(cur, pay_method, curr)
            receipt_res = None
            if paid_amt > 0:
                receipt_res = sync_advance_receipt(cur, {'id': f"PAY-{order_id}", 'order_id': order_id, 'order_no': order_no, 'customer_id': cust_id, 'party_name': c_name or 'العميل', 'amount': paid_amt, 'currency': curr, 'exchange_rate': rate, 'base_amount': (paid_amt * rate), 'payment_method': pay_method, 'account_id': cash_acc, 'date': order_date, 'notes': f"دفعة عربون طلب {order_no} ({c_name or 'العميل'})", 'created_by': resolved_user, 'skip_sync_order': True})

            rem_amt = tot_amt - paid_amt
            if rem_amt != 0 and cust_id and cust_id != 'CUST-GENERAL':
                cur.execute("UPDATE customers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (round(rem_amt * rate, 4), cust_id))

            if prod_status not in ('Delivered', 'Cancelled', 'Ready'):
                c_w, t_w, e_w, f_w, p_w = 0.0, 0.0, 0.0, 0.0, 0.0
                if prod_id or p_name:
                    cur.execute("SELECT bom, labor_cost, packaging_cost FROM products WHERE id = %s OR model_name = %s LIMIT 1;", (prod_id or p_name, p_name))
                    p_r = cur.fetchone()
                    if p_r and isinstance(p_r.get('bom'), dict):
                        bm = p_r['bom'].get('meta') or {}
                        c_w, t_w = clean_num(bm.get('cutter_wage') or 0.0), clean_num(bm.get('tailor_wage') or 0.0)
                        e_w, f_w = clean_num(bm.get('embroiderer_wage') or 0.0), clean_num(bm.get('finisher_wage') or 0.0)
                        p_w = clean_num(bm.get('packaging_cost') or p_r.get('packaging_cost') or 0.0)

                cur.execute("SELECT id, production_order_no FROM production_orders WHERE order_id = %s LIMIT 1;", (order_id,))
                ex_po = cur.fetchone()
                if ex_po:
                    po_no = ex_po.get('production_order_no') or ex_po['id']
                    cur.execute("""
                        UPDATE production_orders SET customer_name = COALESCE(NULLIF(%s, ''), customer_name),
                            product_name = COALESCE(NULLIF(%s, ''), product_name), child_name = COALESCE(NULLIF(%s, ''), child_name),
                            selected_color = COALESCE(NULLIF(%s, ''), selected_color), color = COALESCE(NULLIF(%s, ''), color), dress_color = COALESCE(NULLIF(%s, ''), dress_color),
                            model_image = COALESCE(NULLIF(%s, ''), model_image), due_date = COALESCE(%s::date, due_date),
                            cutter_wage = CASE WHEN %s > 0 THEN %s ELSE cutter_wage END, tailor_wage = CASE WHEN %s > 0 THEN %s ELSE tailor_wage END,
                            embroiderer_wage = CASE WHEN %s > 0 THEN %s ELSE embroiderer_wage END, finisher_wage = CASE WHEN %s > 0 THEN %s ELSE finisher_wage END,
                            packager_wage = CASE WHEN %s > 0 THEN %s ELSE packager_wage END, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s;
                    """, (c_name, p_name, ch_name, color_val, color_val, color_val, model_img, del_date, c_w, c_w, t_w, t_w, e_w, e_w, f_w, f_w, p_w, p_w, ex_po['id']))
                else:
                    po_no = get_next_sequence_number(cur, 'PROD-ORD', fallback_prefix='PROD-ORD-')
                    raw_sz = clean_str(data.get('size_code') or data.get('age_tier') or '6-9Y')
                    po_sz = None if raw_sz in ('EMPTY', '', 'null', 'None') else raw_sz
                    p_type = clean_str(data.get('production_type') or 'custom')
                    po_st, po_stg = determine_initial_po_state(axes['sizing_mode'], axes['material_source'])
                    meas_d = build_standard_size_spec(cur, axes['size_matrix_id'], axes['size_adjustments']) if axes['sizing_mode'] == 'STANDARD_SIZE' else (data.get('measurements_spec') if isinstance(data.get('measurements_spec'), dict) else None)
                    meas_j = json.dumps(meas_d, ensure_ascii=False) if meas_d else None
                    cur.execute("""
                        INSERT INTO production_orders (
                            id, production_order_no, order_id, customer_id, customer_name, product_id, model_id, product_name, child_name,
                            selected_color, color, dress_color, model_image, product_image, stage, start_date, due_date, progress, status, notes,
                            cutter_wage, tailor_wage, embroiderer_wage, finisher_wage, packager_wage,
                            size_code, fabrics_data, total_amount, deposit_amount, remaining_amount, production_type,
                            item_mode, material_source, sizing_mode, size_matrix_id, size_adjustments_json, custom_design_title, standard_size_disclaimer, measurements_spec
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0.0, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s::jsonb
                        );
                    """, (po_no, po_no, order_id, cust_id, c_name or '', prod_id, prod_id, p_name or '', ch_name or '', color_val, color_val, color_val, model_img, img_url, po_stg, order_date, del_date, po_st, notes, c_w, t_w, e_w, f_w, p_w, po_sz, ord_fb_json, tot_amt, paid_amt, max(0.0, tot_amt - paid_amt), p_type, axes['item_mode'], axes['material_source'], axes['sizing_mode'], axes['size_matrix_id'], axes['size_adjustments_json'], axes['custom_design_title'], axes['standard_size_disclaimer'], meas_j))
                    if axes['material_source'] == 'CUSTOMER_CMT':
                        custody_in = data.get('custody') or (items[0].get('custody') if items and isinstance(items[0], dict) else None)
                        if custody_in: attach_cmt_custody_atomic(cur, order_id, first_itm_id, po_no, cust_id, custody_in, resolved_user)
                    log_audit_event(cur=cur, entity_type='production_orders', entity_id=po_no, action='INSERT', new_values={'production_order_no': po_no, 'order_id': order_id, 'size_code': po_sz, 'due_date': del_date}, document_no=po_no, details=f"إنشاء أمر تشغيل {po_no} للطلب {order_no}")

            log_audit_event(entity_type='orders', entity_id=order_id, action='UPDATE' if existing_o else 'INSERT', new_values={'order_no': order_no, 'customer_id': cust_id, 'total_amount': tot_amt, 'currency': curr}, user_id=resolved_user, document_no=order_no, details=f"طلب جديد {order_no} بمبلغ {tot_amt} {curr} للعميل {c_name or 'عام'}", cur=cur)
            v_id = receipt_res.get('id') if isinstance(receipt_res, dict) else None
            v_no = (receipt_res.get('payment_no') or v_id) if isinstance(receipt_res, dict) else None
            res.update({'order_no': order_no, 'id': order_id, 'order_id': order_id, 'voucher_id': v_id, 'voucher_no': v_no, 'receipt_voucher': receipt_res})
            for k in ('created_at', 'updated_at'):
                if res.get(k): res[k] = str(res[k])

    if res and res.get('campaign_id'):
        notify_marketing_attribution_async(res.get('id'), res.get('order_no'), res.get('campaign_id'), res.get('total_amount'), res.get('currency') or 'YER', res.get('base_amount'), 'order_created', res.get('customer_id'))
    return res
