# services/pg/pg_factory_inflow.py
# IAS 2 Finished Goods Stock Inflow (Dr 105.xx / Cr 105.05 WIP) & IFRS Reversal (Zero Hard Delete)

import logging
from .db_pool import get_db_cursor, clean_num, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_inventory_account, resolve_leaf_account
from .pg_sequences import get_next_sequence_number
from .pg_wip_accounting import resolve_wip_account
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_ifrs_reversal import reverse_journals_by_ref
from .journal_lines_helper import post_journal_entry_atomic
from services.security import assert_period_open

logger = logging.getLogger("LittlePrincesses_PG_FactoryInflow")


def _resolve_showroom_wh(cur, base_curr):
    cur.execute("SELECT id, account_id FROM public.warehouses WHERE (id = 'WH-SHOWROOM' OR code = 'WH-SHOWROOM') AND is_active = TRUE LIMIT 1;")
    wh = cur.fetchone()
    if not wh:
        cur.execute("SELECT id, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
        wh = cur.fetchone()
    wh_id = wh['id'] if wh else 'WH-SHOWROOM'
    fg_acc = resolve_leaf_account(cur, (wh.get('account_id') if wh else None) or resolve_inventory_account(cur, wh_id), base_curr)
    return wh_id, fg_acc


def process_stock_inflow(payload):
    """توريد إنتاج تام للمخزن بمتوسط تكلفة مرجح وقيد مزدوج IAS 2 (مدين: المخزن التام / دائن: 105.05 WIP)"""
    data = payload.get('data') or payload
    po_id = clean_str(data.get('id') or data.get('production_order_no') or data.get('order_no') or data.get('order_id'))
    if not po_id:
        return {"success": False, "error": "رقم أمر الإنتاج مطلوب للتوريد"}

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, None)
        cur.execute("""
            SELECT * FROM production_orders
            WHERE id = %s OR production_order_no = %s OR order_id = %s
               OR id = 'PRD-' || %s OR production_order_no = 'PO-' || %s
            LIMIT 1 FOR UPDATE;
        """, (po_id, po_id, po_id, po_id, po_id))
        po = cur.fetchone()
        if not po:
            return {"success": False, "error": f"أمر الإنتاج [{po_id}] غير موجود"}
        if po.get('stock_received'):
            return {"success": True, "already_received": True, "message": f"أمر الإنتاج [{po.get('production_order_no') or po_id}] تم توريده مسبقاً للمخزن"}

        target_po_no = po.get('production_order_no') or f"PO-{po['id']}"
        prod_name, prod_id = (po.get('product_name') or 'موديل راقي'), po.get('product_id')
        pieces_count = max(1, int(clean_num(po.get('pieces_count') or 1)))
        pieces_dec = to_dec(pieces_count)

        wip_mat, wip_lab = to_dec(po.get('wip_material_cost')), to_dec(po.get('wip_labor_cost'))
        wip_ovh, wip_clr = to_dec(po.get('wip_overhead_cost')), to_dec(po.get('wip_cleared_amount'))
        wip_open = max(DEC_0, to_dec(wip_mat + wip_lab + wip_ovh - wip_clr))

        if wip_open > DEC_0:
            total_mfg_cost = wip_open
            fabric_cost_per_piece = to_dec(wip_mat / pieces_dec)
            labor_cost_per_piece = to_dec(wip_lab / pieces_dec)
        else:
            cut_qty = to_dec(po.get('cut_meters') or 0)
            fab_name, fab_u_cost = clean_str(po.get('fabric_name') or ''), DEC_0
            if fab_name:
                cur.execute("SELECT unit_cost FROM inventory WHERE name = %s OR name ILIKE %s OR id = %s LIMIT 1;", (fab_name, f"%{fab_name}%", fab_name))
                fr = cur.fetchone()
                if fr:
                    fab_u_cost = to_dec(fr.get('unit_cost'))
            tot_fab = to_dec(cut_qty * fab_u_cost)
            lab_unit = to_dec(to_dec(po.get('cutter_wage')) + to_dec(po.get('tailor_wage')) + to_dec(po.get('embroiderer_wage')) + to_dec(po.get('finisher_wage')))
            est_total = to_dec(tot_fab + to_dec(lab_unit * pieces_dec))
            if est_total > DEC_0:
                raise ValueError(f"لا يوجد رصيد WIP مفتوح لأمر الإنتاج [{target_po_no}]؛ يجب صرف الخامات أو اعتماد أجور التشغيل قبل التوريد للمخزن لضمان مطابقة IAS 2")
            total_mfg_cost, fabric_cost_per_piece, labor_cost_per_piece = DEC_0, DEC_0, DEC_0

        unit_cost = to_dec(total_mfg_cost / pieces_dec) if total_mfg_cost > DEC_0 else DEC_0
        base_curr = resolve_base_currency(cur)
        wh_id, fg_acc = _resolve_showroom_wh(cur, base_curr)

        if prod_id or prod_name:
            cur.execute("UPDATE products SET cost_price = %s, labor_cost = %s, fabric_cost = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s OR model_name = %s;", (unit_cost, labor_cost_per_piece, fabric_cost_per_piece, prod_id, prod_name))

        cur.execute("SELECT id, quantity, unit_cost FROM inventory WHERE name = %s OR item_code = %s LIMIT 1 FOR UPDATE;", (prod_name, prod_id))
        inv_item = cur.fetchone()
        if inv_item:
            inv_id = inv_item['id']
            old_q, old_c = to_dec(inv_item['quantity']), to_dec(inv_item['unit_cost'])
            new_q = to_dec(old_q + pieces_dec)
            new_c = to_dec(((old_q * old_c) + total_mfg_cost) / new_q) if new_q > DEC_0 else unit_cost
            cur.execute("UPDATE inventory SET quantity = %s, unit_cost = %s, location = %s, status = 'Available', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_q, new_c, wh_id, inv_id))
        else:
            inv_id = generate_id("INV")
            cur.execute("INSERT INTO inventory (id, item_code, name, type, category, unit, quantity, unit_cost, currency, location, status) VALUES (%s, %s, %s, 'Finished', 'فساتين جاهزة', 'قطعة', %s, %s, %s, %s, 'Available');", (inv_id, prod_id or target_po_no, prod_name, pieces_dec, unit_cost, base_curr, wh_id))

        cur.execute("INSERT INTO warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at) VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP) ON CONFLICT (tenant_id, warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP;", (f"WS-{inv_id}-{wh_id}", wh_id, inv_id, pieces_dec))

        tx_id = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
        tx_notes = f"توريد مخزني جاهز لأمر الإنتاج {target_po_no} ({prod_name}) | الكمية: {pieces_count} قطعة | التكلفة: {unit_cost}"
        cur.execute("INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, product_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, transaction_date, created_at) VALUES (%s, %s, %s, %s, 'PRODUCTION_IN', %s, %s, 'production_orders', %s, %s, CURRENT_DATE, CURRENT_TIMESTAMP);", (tx_id, inv_id, wh_id, prod_id, pieces_dec, unit_cost, target_po_no, tx_notes))

        jv_no = None
        if wip_open > DEC_0:
            wip_acc = resolve_leaf_account(cur, resolve_wip_account(cur, 'ACC-105-05'), base_curr)
            jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            post_journal_entry_atomic(
                cur, entry_id=generate_id("JV"), entry_no=jv_no, entry_date=today_str(),
                description=f"توريد بضاعة تامة من التشغيل {target_po_no} ({prod_name})",
                debit_account_id=fg_acc, credit_account_id=wip_acc, amount=wip_open, base_amount=wip_open,
                ref_type='ProductionInflow', ref_id=po['id'], currency=base_curr, notes=tx_notes,
                lines=[
                    (fg_acc, f"مدين - استلام بضاعة تامة {target_po_no}", wip_open, DEC_0, wip_open, DEC_0),
                    (wip_acc, f"دائن - إقفال WIP لأمر الإنتاج {target_po_no}", DEC_0, wip_open, DEC_0, wip_open),
                ],
            )

        cur.execute("UPDATE production_orders SET stock_received = TRUE, wip_cleared_amount = COALESCE(wip_cleared_amount, 0.0) + %s, stage = 'جاهز للتسليم', progress = 100, status = 'Completed', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (wip_open, po['id']))
        refresh_chart_balances_atomic(cur)

    return {
        "success": True,
        "message": f"تم توريد {pieces_count} قطعة من [{prod_name}] للمخزن بنجاح بتكلفة {float(unit_cost)}",
        "data": {
            "production_order_no": target_po_no, "product_name": prod_name, "pieces_count": pieces_count,
            "unit_cost": float(unit_cost), "fabric_cost_per_piece": float(fabric_cost_per_piece),
            "labor_cost_per_piece": float(labor_cost_per_piece), "total_manufacturing_cost": float(total_mfg_cost),
            "entry_no": jv_no, "stock_received": True,
        },
    }


def reverse_stock_inflow(payload):
    """عكس التوريد المخزني وفق IFRS (حركة عكسية PRODUCTION_IN_REVERSAL + قيد عكسي بدون أي حذف مادي)"""
    data = payload.get('data') or payload
    po_id = clean_str(data.get('id') or data.get('production_order_no') or data.get('order_no') or data.get('order_id'))
    if not po_id:
        return {"success": False, "error": "رقم أمر الإنتاج مطلوب لإلغاء التوريد"}

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, None)
        cur.execute("""
            SELECT * FROM production_orders
            WHERE id = %s OR production_order_no = %s OR order_id = %s
               OR id = 'PRD-' || %s OR production_order_no = 'PO-' || %s
            LIMIT 1 FOR UPDATE;
        """, (po_id, po_id, po_id, po_id, po_id))
        po = cur.fetchone()
        if not po:
            return {"success": False, "error": "أمر الإنتاج غير موجود"}
        if not po.get('stock_received'):
            return {"success": False, "error": "هذا الأمر لم يتم توريده للمخزن بعد لإلغائه"}

        target_po_no = po.get('production_order_no') or po['id']
        pieces_dec = to_dec(max(1, int(clean_num(po.get('pieces_count') or 1))))
        cur.execute("SELECT inventory_id, warehouse_id, unit_cost FROM inventory_transactions WHERE reference_type = 'production_orders' AND reference_id = %s AND transaction_type = 'PRODUCTION_IN' ORDER BY created_at DESC LIMIT 1;", (target_po_no,))
        orig_tx = cur.fetchone()
        wh_id = (orig_tx.get('warehouse_id') if orig_tx else None) or 'WH-SHOWROOM'
        orig_u_cost = to_dec(orig_tx.get('unit_cost')) if orig_tx else DEC_0

        inv_id = orig_tx.get('inventory_id') if orig_tx else None
        if inv_id:
            cur.execute("SELECT id, quantity, unit_cost FROM inventory WHERE id = %s LIMIT 1 FOR UPDATE;", (inv_id,))
        else:
            cur.execute("SELECT id, quantity, unit_cost FROM inventory WHERE name = %s OR item_code = %s LIMIT 1 FOR UPDATE;", (po.get('product_name'), po.get('product_id')))
        inv_item = cur.fetchone()
        if inv_item:
            inv_id = inv_item['id']
            cur.execute("SELECT id, quantity, COALESCE(reserved_qty, 0) AS reserved_qty FROM warehouse_stock WHERE warehouse_id = %s AND inventory_id = %s LIMIT 1 FOR UPDATE;", (wh_id, inv_id))
            ws = cur.fetchone()
            ws_avail = to_dec(to_dec(ws['quantity']) - to_dec(ws['reserved_qty'])) if ws else DEC_0
            if ws_avail < pieces_dec:
                raise ValueError(f"لا يمكن عكس التوريد المخزني: الرصيد المتاح ({ws_avail}) أقل من الكمية الموردة ({pieces_dec}) ربما تم بيع جزء منها")
            old_q, old_c = to_dec(inv_item['quantity']), to_dec(inv_item['unit_cost'])
            new_q = to_dec(old_q - pieces_dec)
            rem_val = max(DEC_0, to_dec((old_q * old_c) - to_dec(pieces_dec * orig_u_cost)))
            new_c = to_dec(rem_val / new_q) if new_q > DEC_0 else old_c
            cur.execute("UPDATE warehouse_stock SET quantity = quantity - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (pieces_dec, ws['id']))
            cur.execute("UPDATE inventory SET quantity = %s, unit_cost = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_q, new_c, inv_id))
            tx_id = get_next_sequence_number(cur, 'INV-TXN', fallback_prefix='ITXN-')
            cur.execute("INSERT INTO inventory_transactions (id, inventory_id, warehouse_id, product_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, transaction_date, created_at) VALUES (%s, %s, %s, %s, 'PRODUCTION_IN_REVERSAL', %s, %s, 'production_orders', %s, %s, CURRENT_DATE, CURRENT_TIMESTAMP);", (tx_id, inv_id, wh_id, po.get('product_id'), -pieces_dec, orig_u_cost, target_po_no, f"عكس توريد مخزني لأمر الإنتاج {target_po_no}"))

        cur.execute("SELECT COALESCE(SUM(base_amount), 0) AS s FROM journal_entries WHERE ref_type = 'ProductionInflow' AND ref_id = %s AND status = 'Posted';", (po['id'],))
        rev_wip_amt = to_dec((cur.fetchone() or {}).get('s'))
        rev_jvs = reverse_journals_by_ref(cur, po['id'], ref_type='ProductionInflow', rev_ref_type='ProductionInflow_Reversal', desc_prefix=f"عكس توريد مخزني لأمر الإنتاج {target_po_no}")
        cur.execute("UPDATE production_orders SET stock_received = FALSE, status = 'In Progress', wip_cleared_amount = GREATEST(0.0, COALESCE(wip_cleared_amount, 0.0) - %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (rev_wip_amt, po['id']))
        refresh_chart_balances_atomic(cur)

    return {"success": True, "reversed_journals": [r for r in (rev_jvs or []) if r], "message": f"تم عكس التوريد المخزني لأمر التشغيل {target_po_no} وفق معايير IFRS بنجاح"}
