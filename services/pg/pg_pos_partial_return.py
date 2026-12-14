# services/pg/pg_pos_partial_return.py
# Atomic Partial POS Sales Return (Credit Note): Stock/WA Restoration + VAT-Aware Balanced Revenue & COGS Reversal

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, today_str
from .domain_predicates import has_registered_customer
from .decimal_math import DEC_0, to_dec, allocate_exact, resolve_base_currency
from .account_resolver import resolve_inventory_account, resolve_leaf_account, resolve_receiving_account
from .pg_sequences import get_next_sequence_number
from .pg_pos_return import _resolve_account_dynamic, _insert_balanced_entry
from .pg_vat import build_pos_return_debit_lines
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_audit import log_audit_event, resolve_active_user_id
from services.security import assert_period_open, assert_sufficient_cash_balance


def _find_sale_tx(sale_txns, item_req):
    req_var = clean_str(item_req.get("variant_id"))
    req_inv = clean_str(item_req.get("inventory_id") or item_req.get("item_id") or item_req.get("product_id"))
    for t in sale_txns:
        if req_var and t.get("variant_id") == req_var:
            return t
        if req_inv and t.get("inventory_id") == req_inv:
            return t
    return sale_txns[0] if len(sale_txns) == 1 else None


def return_pos_items_partial(order_ref, payload=None):
    """تنفيذ مرتجع مبيعات جزئي ذري على فاتورة POS مع فصل ضريبة VAT (204) عن الإيراد (401) وعكس COGS بدقة Decimal"""
    data = (payload or {}).get("data") or (payload or {})
    ref = clean_str(order_ref or data.get("order_id") or data.get("order_no"))
    if not ref:
        raise ValueError("رقم فاتورة نقاط البيع مطلوب لإتمام المرتجع الجزئي")
    req_items = data.get("items") or []
    if not req_items:
        raise ValueError("يجب تحديد صنف واحد على الأقل وكميته للمرتجع الجزئي")

    reason = clean_str(data.get("reason") or data.get("notes") or "مرتجع مبيعات جزئي POS")
    return_date = clean_str(data.get("return_date") or data.get("date")) or today_str()
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, return_date)
        user_fk_id = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)

        cur.execute("SELECT * FROM public.orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;", (ref, ref))
        order = cur.fetchone()
        if not order:
            raise ValueError(f"فاتورة نقاط البيع غير موجودة: {ref}")
        order_id, order_no = order["id"], order.get("order_no") or order["id"]
        if str(order.get("status") or "").strip().lower() in ("returned", "cancelled", "مرتجع", "مرتجعة", "ملغي", "ملغى"):
            raise ValueError(f"الفاتورة {order_no} مرتجعة بالكامل أو ملغاة ولا تقبل مرتجعاً جزئياً")

        cur.execute("""
            SELECT inventory_id, variant_id, warehouse_id, ABS(quantity) AS sold_qty, unit_cost
            FROM public.inventory_transactions
            WHERE reference_id = %s AND reference_type = 'orders' AND transaction_type = 'POS_SALE'
            ORDER BY id ASC;
        """, (order_id,))
        sale_txns = cur.fetchall()
        if not sale_txns:
            raise ValueError(f"لا توجد حركات صرف مبيعات POS مسجلة للفاتورة {order_no}")

        cur.execute("SELECT * FROM public.order_items WHERE order_id = %s ORDER BY id ASC;", (order_id,))
        order_items = cur.fetchall()
        order_disc = max(DEC_0, to_dec(order.get("discount") or 0))
        oi_weights = [max(DEC_0, to_dec(o.get("total_price") or 0)) for o in order_items]
        disc_shares = allocate_exact(order_disc, oi_weights) if (order_disc > DEC_0 and sum(oi_weights, DEC_0) > DEC_0) else [DEC_0] * len(order_items)
        disc_by_oi = {o["id"]: disc_shares[i] for i, o in enumerate(order_items)}

        curr = clean_str(order.get("currency") or base_curr)
        rate = to_dec(order.get("exchange_rate") or 1)
        rate = rate if rate > DEC_0 else Decimal("1.0000")
        ret_doc_no = get_next_sequence_number(cur, "SRT", fallback_prefix="SRT-")

        wh_cogs_map, total_cogs, total_ret_rev, total_ret_tax = {}, DEC_0, DEC_0, DEC_0
        matched_reqs = []
        for req in req_items:
            ret_qty = to_dec(req.get("quantity") or req.get("qty") or 0)
            if ret_qty <= DEC_0:
                raise ValueError("كمية المرتجع الجزئي يجب أن تكون أكبر من الصفر")
            tx = _find_sale_tx(sale_txns, req)
            if not tx:
                raise ValueError("تعذر مطابقة الصنف المطلوب إرجاعه مع بنود الفاتورة الأصلية")
            matched_reqs.append((ret_qty, tx))
        matched_reqs.sort(key=lambda pair: (str(pair[1]["inventory_id"] or ""), str(pair[1].get("variant_id") or ""), str(pair[1]["warehouse_id"] or "")))
        for ret_qty, tx in matched_reqs:

            inv_id, var_id, wh_id = tx["inventory_id"], tx.get("variant_id"), tx["warehouse_id"]
            sold_qty, orig_cost = to_dec(tx["sold_qty"]), to_dec(tx["unit_cost"])

            cur.execute("""
                SELECT COALESCE(SUM(ABS(quantity)), 0) AS prev_ret
                FROM public.inventory_transactions
                WHERE reference_id = %s AND inventory_id = %s AND transaction_type = 'RETURN_IN'
                  AND COALESCE(variant_id, '') = COALESCE(%s, '');
            """, (order_id, inv_id, var_id))
            prev_ret = to_dec(cur.fetchone()["prev_ret"])
            if prev_ret + ret_qty > sold_qty:
                raise ValueError(f"كمية المرتجع ({ret_qty}) تتجاوز الكمية القابلة للإرجاع ({to_dec(sold_qty - prev_ret)})")

            oi = next((o for o in order_items if (var_id and o.get("variant_id") == var_id) or not var_id), order_items[0] if order_items else None)
            if oi:
                oi_qty = to_dec(oi.get("quantity") or sold_qty)
                oi_gross = to_dec(oi.get("total_price") or (oi_qty * to_dec(oi.get("unit_price") or 0)))
                oi_net_rev = max(DEC_0, to_dec(oi_gross - disc_by_oi.get(oi["id"], DEC_0)))
                oi_tax = max(DEC_0, to_dec(oi.get("tax_amount") or 0))
                line_ret_rev = to_dec((oi_net_rev * ret_qty) / oi_qty) if oi_qty > DEC_0 else DEC_0
                line_ret_tax = to_dec((oi_tax * ret_qty) / oi_qty) if (oi_qty > DEC_0 and oi_tax > DEC_0) else DEC_0
            else:
                line_ret_rev, line_ret_tax = DEC_0, DEC_0
            total_ret_rev = to_dec(total_ret_rev + line_ret_rev)
            total_ret_tax = to_dec(total_ret_tax + line_ret_tax)

            cur.execute("SELECT id, account_id FROM public.warehouses WHERE id = %s LIMIT 1;", (wh_id,))
            wh_row = cur.fetchone()
            wh_acc = resolve_leaf_account(cur, (wh_row.get("account_id") if wh_row else None) or resolve_inventory_account(cur, wh_id), base_curr)

            cur.execute("SELECT id, quantity, unit_cost FROM public.inventory WHERE id = %s LIMIT 1 FOR UPDATE;", (inv_id,))
            inv_row = cur.fetchone()
            old_q, old_c = to_dec(inv_row["quantity"]), to_dec(inv_row["unit_cost"])
            new_q = to_dec(old_q + ret_qty)
            new_c = to_dec(((old_q * old_c) + (ret_qty * orig_cost)) / new_q) if new_q > DEC_0 else orig_cost

            if var_id:
                cur.execute("UPDATE public.product_variants SET stock_qty = stock_qty + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (ret_qty, var_id))
            cur.execute("""
                INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty, updated_at)
                VALUES (%s, %s, %s, %s, 0.0000, CURRENT_TIMESTAMP)
                ON CONFLICT (tenant_id, warehouse_id, inventory_id) DO UPDATE SET quantity = warehouse_stock.quantity + EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP;
            """, (f"WS-{inv_id}-{wh_id}", wh_id, inv_id, ret_qty))
            cur.execute("UPDATE public.inventory SET quantity = %s, unit_cost = %s, status = 'Available', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_q, new_c, inv_id))

            tx_id = get_next_sequence_number(cur, "INV-TXN", fallback_prefix="INV-TXN-")
            cur.execute("""
                INSERT INTO public.inventory_transactions (
                    id, inventory_id, variant_id, warehouse_id, transaction_type, quantity, unit_cost,
                    reference_id, reference_type, notes, created_by, transaction_date, created_at
                ) VALUES (%s, %s, %s, %s, 'RETURN_IN', %s, %s, %s, 'POS_PARTIAL_RETURN', %s, %s, %s, CURRENT_TIMESTAMP);
            """, (tx_id, inv_id, var_id, wh_id, ret_qty, orig_cost, order_id, f"مرتجع جزئي {ret_doc_no} للفاتورة {order_no}: {reason}", user_fk_id, return_date))

            line_cogs = to_dec(ret_qty * orig_cost)
            if line_cogs > DEC_0:
                wh_cogs_map[wh_acc] = to_dec(wh_cogs_map.get(wh_acc, DEC_0) + line_cogs)
                total_cogs = to_dec(total_cogs + line_cogs)

        total_ret_orig = to_dec(total_ret_rev + total_ret_tax)
        total_ret_base = to_dec(total_ret_orig * rate)
        rev_acc, ar_acc = _resolve_account_dynamic(cur, "rev"), _resolve_account_dynamic(cur, "ar")
        paid_amt = max(DEC_0, to_dec(order.get("paid_amount")))
        refund_acc = resolve_leaf_account(cur, resolve_receiving_account(cur, order.get("payment_method"), curr), curr)
        cash_ref = min(paid_amt, total_ret_orig)
        ar_ref = max(DEC_0, to_dec(total_ret_orig - cash_ref))
        cash_ref_base = total_ret_base if (cash_ref > DEC_0 and ar_ref == DEC_0) else to_dec(cash_ref * rate)
        ar_ref_base = to_dec(total_ret_base - cash_ref_base) if ar_ref > DEC_0 else DEC_0

        jv_ret_no = None
        if total_ret_orig > DEC_0:
            rev_lines = build_pos_return_debit_lines(cur, order_no, rev_acc, total_ret_orig, total_ret_tax, total_ret_base, rate, base_curr)
            if cash_ref > DEC_0:
                assert_sufficient_cash_balance(cur, refund_acc, cash_ref_base)
                rev_lines.append((refund_acc, f"دائن - رد نقدي مرتجع جزئي {order_no}", DEC_0, cash_ref, DEC_0, cash_ref_base))
                pv_no = get_next_sequence_number(cur, "PV", fallback_prefix="PV-")
                cur.execute("""
                    INSERT INTO public.payments (id, payment_no, order_id, customer_id, payment_type, amount, currency, exchange_rate, base_amount, payment_method, reference_no, account_id, date, status, notes, party_name, target_account_id, created_by)
                    VALUES (%s, %s, %s, %s, 'Payment', %s, %s, %s, %s, %s, %s, %s, %s, 'Confirmed', %s, 'عميل (POS)', %s, %s);
                """, (pv_no, pv_no, order_id, order.get("customer_id"), cash_ref, curr, rate, cash_ref_base, order.get("payment_method") or "نقد (كاش)", ret_doc_no, refund_acc, return_date, f"صرف مرتجع جزئي {order_no}: {reason}", rev_acc, user_fk_id))
            if ar_ref > DEC_0:
                rev_lines.append((ar_acc, f"دائن - عكس ذمة مرتجع جزئي {order_no}", DEC_0, ar_ref, DEC_0, ar_ref_base))
                if has_registered_customer(order):
                    cur.execute("UPDATE public.customers SET current_balance = COALESCE(current_balance, 0.0000) - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (ar_ref_base, order["customer_id"]))
            cr_main = refund_acc if cash_ref > DEC_0 else ar_acc
            jv_ret_no = _insert_balanced_entry(
                cur, get_next_sequence_number(cur, "JV", fallback_prefix="JV-"), return_date,
                f"إشعار دائن مرتجع جزئي {ret_doc_no} للفاتورة {order_no} ({reason})",
                rev_acc, cr_main, total_ret_orig, total_ret_base, "POSPartialReturn", ret_doc_no,
                curr, rate, reason, user_fk_id, rev_lines,
            )

        jv_cogs_no = None
        if total_cogs > DEC_0:
            cogs_acc = _resolve_account_dynamic(cur, "cogs")
            cogs_lines = [(wa, f"مدين - استرداد تكلفة مخزون مرتجع جزئي {order_no}", ca, DEC_0, ca, DEC_0) for wa, ca in wh_cogs_map.items()]
            cogs_lines.append((cogs_acc, f"دائن - عكس COGS لمرتجع جزئي {order_no}", DEC_0, total_cogs, DEC_0, total_cogs))
            jv_cogs_no = _insert_balanced_entry(
                cur, get_next_sequence_number(cur, "JV", fallback_prefix="JV-"), return_date,
                f"عكس تكلفة البضاعة المباعة لمرتجع جزئي {ret_doc_no} ({order_no})",
                next(iter(wh_cogs_map.keys())), cogs_acc, total_cogs, total_cogs, "POSPartialReturnCOGS", ret_doc_no,
                base_curr, Decimal("1.0000"), f"عكس COGS {ret_doc_no}", user_fk_id, cogs_lines,
            )

        refresh_chart_balances_atomic(cur)
        log_audit_event("orders", order_id, "POS_PARTIAL_RET", new_values={"return_no": ret_doc_no, "refund": str(total_ret_base), "tax_reversed": str(total_ret_tax), "cogs_reversed": str(total_cogs)}, user_id=user_fk_id, document_no=ret_doc_no, cur=cur)
        return {"success": True, "return_no": ret_doc_no, "order_no": order_no, "refund_amount": total_ret_orig, "tax_reversed": total_ret_tax, "cogs_reversed": total_cogs, "jv_return_no": jv_ret_no, "jv_cogs_no": jv_cogs_no}
